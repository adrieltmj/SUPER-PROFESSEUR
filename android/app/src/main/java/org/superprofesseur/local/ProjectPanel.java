package org.superprofesseur.local;

import android.app.AlertDialog;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;

/** Native documents and editable grid. Explicit save, no automatic code execution. */
final class ProjectPanel{
    private final MainActivity a;
    private final LocalProjects store;
    private final LinearLayout page,grid;
    private final EditText title,body,rows,cols;
    private final Spinner kind;
    private final TextView status,output;
    private final LabPreview chart;
    private final ArrayList<EditText> cells=new ArrayList<>();
    private int nr=0,nc=0,revision=0;
    private String id=null;
    private static final String[] KINDS={"note","code","formula","table"};
    ProjectPanel(MainActivity activity,LinearLayout page,Bundle state){
        a=activity;this.page=page;store=new LocalProjects(a);
        a.add(page,a.text("OMEGA · PROJETS",12,a.gold,true),0);
        a.add(page,a.text("Documents et tableur",28,a.ink,true),8);
        a.add(page,a.text("Notes, code non exécuté, formules et tableaux. Sauvegarde privée à l’application, non chiffrée.",14,a.muted,false),8);
        LinearLayout c=a.col();a.card(c);a.add(page,c,16);
        Button open=a.button("Ouvrir un document",false);a.add(c,open,0);open.setOnClickListener(v->open());
        Button fresh=a.button("Nouveau document",false);a.add(c,fresh,8);fresh.setOnClickListener(v->confirm("Abandonner les modifications non enregistrées ?",()->load(null)));
        title=edit(c,"Titre",100,false);kind=new Spinner(a);ArrayAdapter<String> types=new ArrayAdapter<>(a,android.R.layout.simple_spinner_item,new String[]{"Note","Code (texte)","Formule (texte)","Tableur"});types.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);kind.setAdapter(types);a.add(c,kind,8);
        body=edit(c,"Contenu · texte ou tableau TSV",8000,true);body.setMinLines(5);
        Button indent=a.button("Insérer une indentation",false);a.add(c,indent,8);indent.setOnClickListener(v->{int start=Math.max(0,body.getSelectionStart()),end=Math.max(start,body.getSelectionEnd());body.getText().replace(start,end,"    ");});
        Button save=a.button("Enregistrer le document",true);a.add(c,save,12);save.setOnClickListener(v->save());
        status=a.text("Nouveau document.",14,a.muted,false);
        Button del=a.button("Supprimer le document",false);a.add(c,del,8);del.setOnClickListener(v->{if(id!=null)confirm("Supprimer définitivement le document enregistré ?",()->{try{store.delete(id,revision);load(null);status.setText("Document supprimé.");}catch(RuntimeException e){error(e);}});});
        a.add(c,status,10);
        LinearLayout table=a.col();a.card(table);a.add(page,table,16);a.add(table,a.text("Tableur scientifique",20,a.ink,true),0);
        a.add(table,a.text("Références A1:H20, + − × ÷, SUM, MEAN, MIN, MAX. Applique la grille avant d’enregistrer.",14,a.muted,false),8);
        rows=edit(table,"Lignes (1–20)",2,false);rows.setText("3");cols=edit(table,"Colonnes (1–8)",1,false);cols.setText("4");
        Button create=a.button("Nouvelle grille",false);a.add(table,create,8);create.setOnClickListener(v->{try{int r=Integer.parseInt(rows.getText().toString()),n=Integer.parseInt(cols.getText().toString());if(r<1||r>20||n<1||n>8)throw new IllegalArgumentException("Dimensions invalides.");String[][] x=new String[r][n];for(String[] line:x)java.util.Arrays.fill(line,"0");showGrid(x);}catch(RuntimeException e){error(e);}});
        Button from=a.button("Ouvrir le tableau du document",false);a.add(table,from,8);from.setOnClickListener(v->{try{showGrid(LocalSheet.parse(body.getText().toString()));}catch(RuntimeException e){error(e);}});
        HorizontalScrollView sc=new HorizontalScrollView(a);grid=a.col();sc.addView(grid);a.add(table,sc,12);
        Button apply=a.button("Appliquer à l’éditeur",false);a.add(table,apply,8);apply.setOnClickListener(v->{try{body.setText(LocalSheet.encode(readGrid()));kind.setSelection(3);status.setText("Grille appliquée, pas encore enregistrée.");}catch(RuntimeException e){error(e);}});
        Button calc=a.button("Calculer la grille",true);a.add(table,calc,8);
        output=a.text("",15,a.ink,false);output.setTextIsSelectable(true);a.add(table,output,12);
        chart=new LabPreview(a);table.addView(chart,new LinearLayout.LayoutParams(-1,a.dp(230)));chart.setVisibility(View.GONE);
        calc.setOnClickListener(v->{try{output.setText("");chart.setVisibility(View.GONE);String[][] x=readGrid(),result=LocalSheet.calculate(x);StringBuilder s=new StringBuilder();for(String[] line:result)s.append(String.join("  |  ",line)).append('\n');output.setText(s);chart.setVisibility(View.GONE);if(x.length>=2){try{chart.curve(LocalSheet.series(x,0));chart.setVisibility(View.VISIBLE);status.setText("Calcul exact ; graphique approximatif de la colonne A (index des lignes).");}catch(IllegalArgumentException e){status.setText("Calcul exact ; graphique hors limites.");}}}catch(RuntimeException e){error(e);}});
        if(state!=null){id=state.getString("projectId");revision=state.getInt("projectRevision");title.setText(state.getString("projectTitle",""));body.setText(state.getString("projectBody",""));kind.setSelection(Math.max(0,Math.min(3,state.getInt("projectKind"))));String draft=state.getString("projectGrid");if(draft!=null)try{showGrid(LocalSheet.parse(draft));}catch(IllegalArgumentException ignored){}}
    }
    private EditText edit(LinearLayout parent,String label,int limit,boolean multi){
        a.add(parent,a.text(label,14,a.muted,true),10);EditText e=new EditText(a);e.setTextColor(a.ink);e.setContentDescription(label);e.setSingleLine(!multi);e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(limit)});e.setBackground(a.shape(a.field,a.border,10));e.setPadding(a.dp(12),a.dp(10),a.dp(12),a.dp(10));a.add(parent,e,6);return e;
    }
    private void confirm(String message,Runnable action){new AlertDialog.Builder(a).setMessage(message).setNegativeButton("Annuler",null).setPositiveButton("Continuer",(d,w)->action.run()).show();}
    private void open(){try{ArrayList<LocalProjects.Doc> docs=store.list();if(docs.isEmpty()){status.setText("Aucun document enregistré.");return;}String[] labels=new String[docs.size()];for(int i=0;i<labels.length;i++)labels[i]=docs.get(i).title+" · v"+docs.get(i).revision;new AlertDialog.Builder(a).setTitle("Documents locaux").setItems(labels,(d,i)->confirm("Remplacer le brouillon actuel ?",()->{try{load(store.get(docs.get(i).id));}catch(RuntimeException e){error(e);}})).setNegativeButton("Annuler",null).show();}catch(RuntimeException e){error(e);}}
    private void load(LocalProjects.Doc d){id=d==null?null:d.id;revision=d==null?0:d.revision;title.setText(d==null?"":d.title);body.setText(d==null?"":d.content);kind.setSelection(d==null?0:java.util.Arrays.asList(KINDS).indexOf(d.kind));grid.removeAllViews();cells.clear();nr=nc=0;output.setText("");chart.setVisibility(View.GONE);status.setText(d==null?"Nouveau document.":"Document chargé · v"+revision);if(d!=null&&d.kind.equals("table"))showGrid(LocalSheet.parse(d.content));}
    private void save(){try{LocalProjects.Doc d=store.save(id,revision,title.getText().toString(),KINDS[kind.getSelectedItemPosition()],body.getText().toString());id=d.id;revision=d.revision;status.setText("Enregistré · version "+revision);}catch(RuntimeException e){error(e);}}
    private void error(RuntimeException e){status.setText(e instanceof IllegalArgumentException?e.getMessage():"Opération locale indisponible.");Toast.makeText(a,status.getText(),Toast.LENGTH_SHORT).show();}
    private void showGrid(String[][] x){grid.removeAllViews();cells.clear();nr=x.length;nc=x[0].length;rows.setText(String.valueOf(nr));cols.setText(String.valueOf(nc));output.setText("");chart.setVisibility(View.GONE);for(int r=0;r<nr;r++){LinearLayout line=a.row();for(int c=0;c<nc;c++){EditText e=new EditText(a);e.setTextColor(a.ink);e.setSingleLine(true);e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});e.setText(x[r][c]);e.setContentDescription(""+(char)('A'+c)+(r+1));line.addView(e,new LinearLayout.LayoutParams(a.dp(104),a.dp(48)));cells.add(e);e.addTextChangedListener(new android.text.TextWatcher(){public void beforeTextChanged(CharSequence s,int st,int n,int after){}public void onTextChanged(CharSequence s,int st,int before,int n){output.setText("");chart.setVisibility(View.GONE);}public void afterTextChanged(android.text.Editable s){}});}grid.addView(line);}}
    private String[][] readGrid(){if(nr==0||nc==0)throw new IllegalArgumentException("Crée une grille.");String[][] x=new String[nr][nc];for(int r=0;r<nr;r++)for(int c=0;c<nc;c++)x[r][c]=cells.get(r*nc+c).getText().toString();return x;}
    void state(Bundle b){b.putString("projectId",id);b.putInt("projectRevision",revision);b.putString("projectTitle",title.getText().toString());b.putString("projectBody",body.getText().toString());b.putInt("projectKind",kind.getSelectedItemPosition());if(nr>0)try{b.putString("projectGrid",LocalSheet.encode(readGrid()));}catch(IllegalArgumentException ignored){}}
    void close(){store.close();}
}
