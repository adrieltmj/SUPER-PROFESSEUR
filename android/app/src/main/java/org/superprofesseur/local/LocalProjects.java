package org.superprofesseur.local;

import android.content.Context;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.UUID;

/** Device-private SQLite workspace. No cloud synchronization or database encryption. */
final class LocalProjects extends SQLiteOpenHelper{
    static final class Doc{
        final String id,title,kind,content;final int revision;
        Doc(String i,String t,String k,String c,int r){id=i;title=t;kind=k;content=c;revision=r;}
    }
    LocalProjects(Context context){super(context,"omega_projects.sqlite",null,1);}
    @Override public void onCreate(SQLiteDatabase db){db.execSQL("CREATE TABLE projects(id TEXT PRIMARY KEY,title TEXT NOT NULL,kind TEXT NOT NULL,content TEXT NOT NULL,revision INTEGER NOT NULL,updated INTEGER NOT NULL)");}
    @Override public void onUpgrade(SQLiteDatabase db,int oldVersion,int newVersion){throw new IllegalStateException("Migration non prise en charge");}
    static void validate(String title,String kind,String content){
        if(title==null||title.trim().isEmpty()||title.length()>100||title.matches("(?s).*[\\x00-\\x1f].*"))throw new IllegalArgumentException("Titre de 1 à 100 caractères requis.");
        if(!("note".equals(kind)||"code".equals(kind)||"formula".equals(kind)||"table".equals(kind)))throw new IllegalArgumentException("Type inconnu.");
        if(content==null||content.indexOf('\0')>=0||content.getBytes(StandardCharsets.UTF_8).length>8000)throw new IllegalArgumentException("Document limité à 8 000 octets UTF-8.");
        if(kind.equals("table"))LocalSheet.calculate(LocalSheet.parse(content));
    }
    ArrayList<Doc> list(){
        ArrayList<Doc> out=new ArrayList<>();
        try(Cursor c=getReadableDatabase().rawQuery("SELECT id,title,kind,revision FROM projects ORDER BY updated DESC,id",null)){
            while(c.moveToNext())out.add(new Doc(c.getString(0),c.getString(1),c.getString(2),"",c.getInt(3)));
        }return out;
    }
    Doc get(String id){
        try(Cursor c=getReadableDatabase().rawQuery("SELECT title,kind,content,revision FROM projects WHERE id=?",new String[]{id})){
            if(!c.moveToFirst())throw new IllegalArgumentException("Document introuvable.");return new Doc(id,c.getString(0),c.getString(1),c.getString(2),c.getInt(3));
        }
    }
    Doc save(String id,int expected,String title,String kind,String content){
        validate(title,kind,content);SQLiteDatabase db=getWritableDatabase();db.beginTransaction();
        try{
            ContentValues v=new ContentValues();v.put("title",title.trim());v.put("kind",kind);v.put("content",content);v.put("updated",System.currentTimeMillis());v.put("revision",expected+1);
            if(id==null){
                try(Cursor c=db.rawQuery("SELECT count(*) FROM projects",null)){c.moveToFirst();if(c.getInt(0)>=100)throw new IllegalArgumentException("Limite de 100 documents.");}
                id=UUID.randomUUID().toString();v.put("id",id);db.insertOrThrow("projects",null,v);
            }else if(db.update("projects",v,"id=? AND revision=?",new String[]{id,String.valueOf(expected)})!=1)throw new IllegalArgumentException("Version modifiée : recharge le document.");
            db.setTransactionSuccessful();return new Doc(id,title.trim(),kind,content,expected+1);
        }finally{db.endTransaction();}
    }
    byte[] snapshot()throws java.io.IOException{
        SQLiteDatabase db=getReadableDatabase();java.io.ByteArrayOutputStream bytes=new java.io.ByteArrayOutputStream();
        java.io.DataOutputStream out=new java.io.DataOutputStream(bytes);
        db.beginTransaction();
        try{
            ArrayList<Doc> docs=list();out.writeInt(1);out.writeInt(docs.size());
            for(Doc item:docs){Doc d=get(item.id);validate(d.title,d.kind,d.content);out.writeUTF(d.title);out.writeUTF(d.kind);out.writeUTF(d.content);}
            db.setTransactionSuccessful();
        }finally{db.endTransaction();}
        out.flush();return bytes.toByteArray();
    }
    int importCopies(byte[] data)throws java.io.IOException{
        if(data.length>BackupCipher.MAX)throw new IllegalArgumentException("Sauvegarde trop grande.");
        java.io.DataInputStream in=new java.io.DataInputStream(new java.io.ByteArrayInputStream(data));
        if(in.readInt()!=1)throw new IllegalArgumentException("Version de sauvegarde inconnue.");
        int n=in.readInt();if(n<0||n>100)throw new IllegalArgumentException("Nombre de documents invalide.");
        ArrayList<Doc> docs=new ArrayList<>();
        for(int i=0;i<n;i++){String t=in.readUTF(),k=in.readUTF(),c=in.readUTF();validate(t,k,c);docs.add(new Doc(null,t,k,c,1));}
        if(in.read()!=-1)throw new IllegalArgumentException("Données inattendues.");
        SQLiteDatabase db=getWritableDatabase();db.beginTransaction();
        try{
            try(Cursor c=db.rawQuery("SELECT count(*) FROM projects",null)){c.moveToFirst();if(c.getInt(0)+n>100)throw new IllegalArgumentException("Capacité insuffisante ; aucun document importé.");}
            for(Doc d:docs){ContentValues v=new ContentValues();v.put("id",UUID.randomUUID().toString());v.put("title",d.title);v.put("kind",d.kind);v.put("content",d.content);v.put("revision",1);v.put("updated",System.currentTimeMillis());db.insertOrThrow("projects",null,v);}
            db.setTransactionSuccessful();return n;
        }finally{db.endTransaction();}
    }
    void delete(String id,int revision){if(getWritableDatabase().delete("projects","id=? AND revision=?",new String[]{id,String.valueOf(revision)})!=1)throw new IllegalArgumentException("Document modifié ou absent.");}
}
