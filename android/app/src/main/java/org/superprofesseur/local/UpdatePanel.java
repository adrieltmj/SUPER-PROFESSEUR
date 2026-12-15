package org.superprofesseur.local;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;
import android.widget.*;
import android.text.InputFilter;
import java.io.*;
import java.util.Arrays;
import java.util.HashSet;

/** User-selected files only. No network, install permission or silent updates. */
final class UpdatePanel{
    static final int APK=720,EXPORT=721,IMPORT=722;
    private final MainActivity a;
    private final TextView status;
    private final EditText password;
    private final Button verify,save,load;
    private boolean busy;
    private char[] pending;
    UpdatePanel(MainActivity a,LinearLayout page){
        this.a=a;
        a.add(page,a.text("AEGIS · MISES À JOUR",12,a.gold,true),0);a.add(page,a.text("Versions et sauvegardes",28,a.ink,true),8);
        String version="inconnue";
        try{version=a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionName;}catch(PackageManager.NameNotFoundException ignored){}
        a.add(page,a.text("Version installée : "+version,16,a.ink,true),14);
        a.add(page,a.text("Choisis un APK obtenu auprès d’une source de confiance. Contrôle préliminaire du nom, de la version et des certificats de signature. Android doit encore vérifier le fichier lors de l’installation. Aucun téléchargement automatique.",14,a.muted,false),8);
        verify=a.button("Contrôler un APK local",false);a.add(page,verify,12);verify.setOnClickListener(v->pick(APK));
        a.add(page,a.text("Sauvegarde chiffrée des documents enregistrés",20,a.ink,true),20);
        a.add(page,a.text("AES-256-GCM. Phrase secrète forte à conserver séparément. La restauration crée des copies, dans la limite de 100 documents. Les brouillons, l’historique et les réglages ne sont pas inclus. La base active reste non chiffrée.",14,a.muted,false),8);
        password=new EditText(a);password.setTextColor(a.ink);password.setHintTextColor(a.muted);password.setHint("Phrase secrète (12 caractères minimum)");password.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);password.setFilters(new InputFilter[]{new InputFilter.LengthFilter(128)});password.setSaveEnabled(false);a.add(page,password,12);
        save=a.button("Exporter une sauvegarde",false);a.add(page,save,10);save.setOnClickListener(v->pick(EXPORT));
        load=a.button("Importer des copies",false);a.add(page,load,8);load.setOnClickListener(v->pick(IMPORT));
        status=a.text("Aucune opération effectuée.",14,a.muted,false);status.setTextIsSelectable(true);a.add(page,status,16);
    }
    private void controls(boolean enabled){verify.setEnabled(enabled);save.setEnabled(enabled);load.setEnabled(enabled);password.setEnabled(enabled);}
    private void clear(){if(pending!=null)Arrays.fill(pending,'\0');pending=null;}
    private void pick(int code){
        if(busy)return;clear();
        if(code!=APK){int n=password.length();if(n<12||n>128){status.setText("Phrase secrète de 12 à 128 caractères requise.");return;}
            pending=new char[n];password.getText().getChars(0,n,pending,0);password.setText("");}
        Intent intent=new Intent(code==EXPORT?Intent.ACTION_CREATE_DOCUMENT:Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType(code==APK?"application/vnd.android.package-archive":code==EXPORT?"application/octet-stream":"*/*");
        if(code==EXPORT)intent.putExtra(Intent.EXTRA_TITLE,"super-professeur-documents.spbackup");
        busy=true;controls(false);try{a.startActivityForResult(intent,code);}catch(RuntimeException e){busy=false;controls(true);clear();status.setText("Sélecteur de fichiers indisponible.");}
    }
    boolean result(int code,int result,Intent data){
        if(code!=APK&&code!=EXPORT&&code!=IMPORT)return false;
        busy=false;controls(true);
        if(result!=Activity.RESULT_OK||data==null||data.getData()==null){clear();return true;}
        char[] secret=pending;pending=null;if(code!=APK&&secret==null){status.setText("Opération annulée après changement d’écran. Recommence.");return true;}
        Uri uri=data.getData();busy=true;controls(false);status.setText("Contrôle local en cours…");
        new Thread(()->{String message;try{
            if(code==APK)message=checkApk(uri);
            else try(LocalProjects db=new LocalProjects(a.getApplicationContext())){
                if(code==EXPORT){
                    byte[] plain=db.snapshot(),encrypted;
                    try{encrypted=BackupCipher.encrypt(plain,secret);}finally{Arrays.fill(plain,(byte)0);}
                    try(OutputStream out=a.getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException();out.write(encrypted);out.flush();}
                    message="Sauvegarde chiffrée exportée. Conserve la phrase secrète.";
                }else{
                    byte[] raw=read(uri,BackupCipher.MAX+128),plain=BackupCipher.decrypt(raw,secret);
                    try{message=db.importCopies(plain)+" document(s) importé(s) comme copies.";}finally{Arrays.fill(plain,(byte)0);}
                }
            }
        }catch(Exception e){message=e instanceof IllegalArgumentException?e.getMessage():"Opération refusée ou indisponible : fichier, signature, phrase secrète ou stockage à contrôler.";}
        finally{if(secret!=null)Arrays.fill(secret,'\0');}
        final String report=message;a.runOnUiThread(()->{busy=false;if(!a.isDestroyed()){status.setText(report);controls(true);}});
        },"omega-file-check").start();return true;
    }
    private byte[] read(Uri uri,int max)throws IOException{
        try(InputStream in=a.getContentResolver().openInputStream(uri);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            if(in==null)throw new IOException();copy(in,out,max);return out.toByteArray();
        }
    }
    private static void copy(InputStream in,OutputStream out,long max)throws IOException{
        byte[] b=new byte[65536];long count=0;int n;while((n=in.read(b))!=-1){count+=n;if(count>max)throw new IOException("File too large");out.write(b,0,n);}
    }
    private String checkApk(Uri uri)throws Exception{
        File f=File.createTempFile("omega-check-",".apk",a.getCacheDir());
        try{
            try(InputStream in=a.getContentResolver().openInputStream(uri);OutputStream out=new FileOutputStream(f)){if(in==null)throw new IOException();copy(in,out,256L*1024*1024);}
            PackageManager pm=a.getPackageManager();int flags=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
            PackageInfo next=pm.getPackageArchiveInfo(f.getAbsolutePath(),flags),old=pm.getPackageInfo(a.getPackageName(),flags);
            if(next==null||!a.getPackageName().equals(next.packageName))throw new IllegalArgumentException("Paquet incompatible.");
            long n=Build.VERSION.SDK_INT>=28?next.getLongVersionCode():next.versionCode,o=Build.VERSION.SDK_INT>=28?old.getLongVersionCode():old.versionCode;
            if(n<=o)throw new IllegalArgumentException("Version non supérieure à celle installée.");
            Signature[] x=Build.VERSION.SDK_INT>=28?(next.signingInfo==null?null:next.signingInfo.getApkContentsSigners()):next.signatures;
            Signature[] y=Build.VERSION.SDK_INT>=28?(old.signingInfo==null?null:old.signingInfo.getApkContentsSigners()):old.signatures;
            if(x==null||y==null||x.length==0||!new HashSet<>(Arrays.asList(x)).equals(new HashSet<>(Arrays.asList(y))))throw new IllegalArgumentException("Certificat différent : ne désinstalle pas l’application sans sauvegarde.");
            java.security.MessageDigest md=java.security.MessageDigest.getInstance("SHA-256");try(InputStream in=new FileInputStream(f)){byte[] b=new byte[65536];int k;while((k=in.read(b))!=-1)md.update(b,0,k);}
            StringBuilder hash=new StringBuilder();for(byte b:md.digest())hash.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
            return "Contrôle préliminaire réussi : "+next.versionName+".\nSHA-256 : "+hash+"\nAucune installation effectuée ; vérification finale par Android requise. Utilise exactement le fichier contrôlé.";
        }finally{f.delete();}
    }
    void close(){clear();password.setText("");}
}
