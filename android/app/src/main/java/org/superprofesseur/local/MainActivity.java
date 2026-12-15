package org.superprofesseur.local;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.InputFilter;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.util.ArrayList;

public final class MainActivity extends Activity {
    private static final int BG=0xff101721,PANEL=0xff172333,INK=0xffe6edf5,MUTED=0xffb7c7d8,ACCENT=0xff254c65;
    private LinearLayout form,results;
    private TextView result,method,verification,scope;
    private Spinner selector;
    private final ArrayList<EditText> fields=new ArrayList<>();
    private int selected=0;
    private boolean restoring=false;
    private String[] savedInputs;
    int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    TextView text(String value,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,dp(5),0,dp(5));
        if(bold)t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);return t;
    }
    LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    void panel(LinearLayout l){GradientDrawable bg=new GradientDrawable();bg.setColor(PANEL);bg.setCornerRadius(dp(12));bg.setStroke(dp(1),0xff344255);l.setBackground(bg);l.setPadding(dp(16),dp(16),dp(16),dp(16));}
    Button button(String label){Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextColor(INK);b.setBackgroundTintList(android.content.res.ColorStateList.valueOf(ACCENT));b.setMinHeight(dp(48));return b;}
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        if(state!=null){selected=Math.max(0,Math.min(ScienceEngine.TOOLS.length-1,state.getInt("tool",0)));savedInputs=state.getStringArray("inputs");restoring=true;}
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setBackgroundColor(BG);
        LinearLayout root=column();root.setFitsSystemWindows(true);root.setPadding(dp(16),dp(16),dp(16),dp(16));scroll.addView(root);
        LinearLayout branding=new LinearLayout(this);branding.setGravity(android.view.Gravity.CENTER_VERTICAL);
        ImageView logo=new ImageView(this);logo.setImageResource(R.drawable.brand_dark);logo.setScaleType(ImageView.ScaleType.FIT_CENTER);logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        branding.addView(logo,new LinearLayout.LayoutParams(dp(64),dp(64)));
        LinearLayout names=column();names.setPadding(dp(12),0,0,0);
        names.addView(text("SUPER PROFESSEUR",24,INK,true));
        names.addView(text("OMEGA · Atelier scientifique autonome",15,MUTED,false));
        branding.addView(names,new LinearLayout.LayoutParams(0,-2,1));root.addView(branding);
        root.addView(text("Hors ligne • Calculs déterministes • Aucun serveur requis",13,0xff7dd3fc,false));
        LinearLayout workspace=new LinearLayout(this);
        boolean wide=getResources().getConfiguration().screenWidthDp>=720;
        workspace.setOrientation(wide?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);root.addView(workspace);
        LinearLayout controls=column();panel(controls);results=column();panel(results);
        if(wide){
            workspace.addView(controls,new LinearLayout.LayoutParams(0,-2,1));
            LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(0,-2,1);rp.setMarginStart(dp(12));workspace.addView(results,rp);
        }else{
            workspace.addView(controls,new LinearLayout.LayoutParams(-1,-2));
            LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.topMargin=dp(12);workspace.addView(results,rp);
        }
        controls.addView(text("Instruments",18,INK,true));
        selector=new Spinner(this);ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,ScienceEngine.TOOLS);adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);selector.setAdapter(adapter);controls.addView(selector,new LinearLayout.LayoutParams(-1,dp(52)));
        form=column();controls.addView(form);
        Button run=button("Calculer et vérifier");controls.addView(run);
        Button reset=button("Réinitialiser les paramètres");controls.addView(reset);
        results.addView(text("Résultat",18,INK,true));result=text("Choisis un instrument.",24,0xff7dd3fc,true);result.setTextIsSelectable(true);results.addView(result);
        results.addView(text("Méthode de résolution",16,INK,true));method=text("",16,MUTED,false);method.setTextIsSelectable(true);results.addView(method);
        results.addView(text("Contrôle",16,INK,true));verification=text("",15,MUTED,false);verification.setTextIsSelectable(true);results.addView(verification);
        scope=text("",13,MUTED,false);results.addView(scope);
        root.addView(text("Prototype natif : sept outils scientifiques intégrés. Pas de modèle neuronal ni de moteur Python embarqué.",13,MUTED,false));
        selector.setSelection(selected);
        rebuild(restoring?savedInputs:null);restoring=false;savedInputs=null;
        selector.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int pos,long id){if(pos!=selected){selected=pos;rebuild(null);}}
            public void onNothingSelected(AdapterView<?> p){}
        });
        run.setOnClickListener(v->calculate());reset.setOnClickListener(v->rebuild(null));
        setContentView(scroll);
    }
    private void rebuild(String[] values){
        fields.clear();form.removeAllViews();String[] labels=ScienceEngine.labels(selected),defaults=ScienceEngine.defaults(selected);
        for(int i=0;i<labels.length;i++){
            TextView label=text(labels[i],14,INK,false);form.addView(label);
            EditText field=new EditText(this);field.setSingleLine(true);field.setTextColor(INK);field.setTextSize(16);field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});
            field.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            field.setText(values!=null&&values.length==labels.length?values[i]:defaults[i]);field.setId(View.generateViewId());label.setLabelFor(field.getId());form.addView(field,new LinearLayout.LayoutParams(-1,dp(50)));fields.add(field);
        }
        result.setText("Prêt à calculer.");method.setText("");verification.setText("");scope.setText("");
    }
    private String[] inputs(){String[] a=new String[fields.size()];for(int i=0;i<a.length;i++)a[i]=fields.get(i).getText().toString();return a;}
    private void calculate(){
        try{
            ScienceEngine.Result r=ScienceEngine.solve(selected,inputs());result.setText(r.value);method.setText(r.method);verification.setText(r.verification);scope.setText(r.scope);
        }catch(IllegalArgumentException e){result.setText("Paramètres invalides");method.setText(e.getMessage());verification.setText("");scope.setText("");}
        catch(IllegalStateException e){result.setText("Calcul non vérifié");method.setText("Le contrôle interne a échoué.");verification.setText("");scope.setText("");}
    }
    @Override protected void onSaveInstanceState(Bundle out){out.putInt("tool",selected);out.putStringArray("inputs",inputs());super.onSaveInstanceState(out);}
}
