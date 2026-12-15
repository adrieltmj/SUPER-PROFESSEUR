package org.superprofesseur.local;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputFilter;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import java.util.ArrayList;

/** Native offline workbench: responsive rail, explicit instruments and local theme. */
public final class MainActivity extends Activity {
    private static final String[] CATEGORIES={"MATHÉMATIQUES","MATHÉMATIQUES","PHYSIQUE","ÉLECTRICITÉ","STATISTIQUES","GÉOMÉTRIE","ÉLECTRICITÉ"};
    private static final String[] MARKS={"ƒ","x","E","Ω","μ","V","P"};
    private static final String[] FORMULAS={"a + b  /  a − b  /  a × b  /  a ÷ b","ax + b = c","E = ½ mv²","U = R × I","μ = (n₁m₁ + n₂m₂) / (n₁ + n₂)","V = L × l × h","P = U × I"};
    private static final String[] DETAILS={"Additionner, soustraire, multiplier ou diviser des fractions.","Isoler l'inconnue et contrôler la solution par substitution.","Calculer l'énergie d'un corps en mouvement.","Calculer la tension aux bornes d'une résistance idéale.","Combiner deux moyennes en tenant compte des effectifs.","Étudier un solide rectangulaire idéal.","Calculer la puissance électrique en courant continu."};
    private int bg,panel,ink,muted,border,field,gold,accent,good,warning;
    private boolean light,wide,dual,validResult=false,building=false;
    private int selected=0;
    private String operation="+";
    private final String[][] drafts=new String[7][];
    private final ArrayList<EditText> fields=new ArrayList<>();
    private final ArrayList<Button> navigation=new ArrayList<>(),ops=new ArrayList<>();
    private LinearLayout form,content;
    private TextView category,title,description,formula,result,method,verification,scope,status;
    private Button copy;
    int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    void palette(){
        bg=light?0xfff4f5f8:0xff101722;panel=light?0xffffffff:0xff182333;
        ink=light?0xff18263e:0xfff0f3f8;muted=light?0xff59697b:0xffaab9cc;
        border=light?0xffdce2e9:0xff344257;field=light?0xfff7f9fc:0xff111b29;
        gold=light?0xff9b691b:0xffe4b967;accent=light?0xfff1e5c9:0xff453a26;
        good=light?0xff16704b:0xff86d7b0;warning=light?0xffa03c25:0xffffaa92;
    }
    LinearLayout col(){LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.VERTICAL);return v;}
    LinearLayout row(){LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.HORIZONTAL);v.setGravity(Gravity.CENTER_VERTICAL);return v;}
    GradientDrawable shape(int fill,int stroke,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(radius));if(stroke!=0)d.setStroke(dp(1),stroke);return d;
    }
    TextView text(String value,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(color);t.setFontFeatureSettings("kern");
        t.setIncludeFontPadding(false);t.setLineSpacing(dp(3),1f);if(bold)t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));return t;
    }
    void add(LinearLayout parent,View child,int top){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(top);parent.addView(child,p);}
    void card(LinearLayout v){v.setBackground(shape(panel,border,16));v.setPadding(dp(18),dp(18),dp(18),dp(18));}
    Button button(String label,boolean primary){
        Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextSize(14);b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setMinWidth(0);b.setMinimumWidth(0);
        b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));b.setTextColor(primary?0xff241c10:ink);b.setPadding(dp(12),dp(9),dp(12),dp(9));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(light?0x22000000:0x22ffffff),shape(primary?0xffe4b967:field,primary?0:border,10),null));return b;
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        light=getPreferences(MODE_PRIVATE).getBoolean("light",false);
        boolean recalc=false;
        if(state!=null){
            selected=Math.max(0,Math.min(6,state.getInt("tool",0)));
            for(int i=0;i<7;i++)drafts[i]=state.getStringArray("draft"+i);
            recalc=state.getBoolean("valid",false);
        }
        palette();
        int width=getResources().getConfiguration().screenWidthDp;wide=width>=720;dual=width>=940;
        LinearLayout root=col();root.setBackgroundColor(bg);
        root.setOnApplyWindowInsetsListener((v,insets)->{
            if(android.os.Build.VERSION.SDK_INT>=30){
                android.graphics.Insets s=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
                v.setPadding(s.left,s.top,s.right,s.bottom);
            }else{v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());}
            return insets;
        });
        if(android.os.Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);
        else root.setFitsSystemWindows(true);
        getWindow().setStatusBarColor(bg);getWindow().setNavigationBarColor(bg);
        getWindow().getDecorView().setSystemUiVisibility(light?View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR:0);
        LinearLayout header=row();header.setPadding(dp(18),dp(14),dp(18),dp(14));header.setBackgroundColor(panel);
        ImageView logo=new ImageView(this);logo.setImageResource(light?R.drawable.brand_light:R.drawable.brand_dark);logo.setScaleType(ImageView.ScaleType.FIT_CENTER);logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        header.addView(logo,new LinearLayout.LayoutParams(dp(48),dp(48)));
        LinearLayout name=col();name.setPadding(dp(12),0,dp(8),0);add(name,text("SUPER PROFESSEUR",wide?20:16,ink,true),0);add(name,text("Atelier scientifique",12,muted,false),4);
        header.addView(name,new LinearLayout.LayoutParams(0,-2,1));
        if(wide){TextView offline=text("●  Hors ligne",13,good,true);offline.setPadding(0,0,dp(16),0);header.addView(offline);}
        Button theme=button(light?"Sombre":"Clair",false);theme.setContentDescription(light?"Activer le thème sombre":"Activer le thème clair");
        theme.setOnClickListener(v->{getPreferences(MODE_PRIVATE).edit().putBoolean("light",!light).apply();recreate();});header.addView(theme,new LinearLayout.LayoutParams(-2,-2));
        root.addView(header,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout body=wide?row():col();body.setGravity(Gravity.TOP);
        root.addView(body,new LinearLayout.LayoutParams(-1,0,1));
        if(wide){
            ScrollView navScroll=new ScrollView(this);navScroll.setFillViewport(true);navScroll.setBackgroundColor(panel);
            LinearLayout rail=col();rail.setPadding(dp(12),dp(20),dp(12),dp(20));navScroll.addView(rail);
            TextView label=text("INSTRUMENTS",11,muted,true);label.setLetterSpacing(.12f);label.setPadding(dp(8),0,0,0);add(rail,label,0);
            for(int i=0;i<7;i++){final int index=i;Button n=button(MARKS[i]+"   "+ScienceEngine.TOOLS[i],false);n.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);n.setOnClickListener(v->choose(index));navigation.add(n);add(rail,n,7);}
            add(rail,text("7 instruments locaux\nAucun serveur requis",12,muted,false),24);
            body.addView(navScroll,new LinearLayout.LayoutParams(dp(218),-1));
        }else{
            HorizontalScrollView nav=new HorizontalScrollView(this);nav.setHorizontalScrollBarEnabled(false);LinearLayout chips=row();chips.setPadding(dp(14),dp(10),dp(14),dp(10));
            for(int i=0;i<7;i++){final int index=i;Button n=button(MARKS[i]+"  "+ScienceEngine.TOOLS[i],false);n.setOnClickListener(v->choose(index));navigation.add(n);LinearLayout.LayoutParams np=new LinearLayout.LayoutParams(-2,-2);np.setMarginEnd(dp(8));chips.addView(n,np);}
            nav.addView(chips);body.addView(nav,new LinearLayout.LayoutParams(-1,-2));
        }
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);content=col();int pad=wide?24:16;content.setPadding(dp(pad),dp(pad),dp(pad),dp(pad));scroll.addView(content);
        body.addView(scroll,wide?new LinearLayout.LayoutParams(0,-1,1):new LinearLayout.LayoutParams(-1,0,1));
        category=text("",12,gold,true);category.setLetterSpacing(.10f);add(content,category,0);
        title=text("",wide?30:25,ink,true);add(content,title,8);
        description=text("",15,muted,false);add(content,description,8);
        LinearLayout workspace=dual?row():col();workspace.setGravity(Gravity.TOP);add(content,workspace,20);
        LinearLayout controls=col();card(controls);LinearLayout output=col();card(output);
        if(dual){
            workspace.addView(controls,new LinearLayout.LayoutParams(0,-2,1));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMarginStart(dp(16));workspace.addView(output,p);
        }else{add(workspace,controls,0);add(workspace,output,16);}
        add(controls,text("01  ·  Paramètres",18,ink,true),0);
        formula=text("",18,gold,true);formula.setBackground(shape(accent,0,10));formula.setPadding(dp(12),dp(12),dp(12),dp(12));add(controls,formula,14);
        form=col();add(controls,form,8);
        Button run=button("Calculer et vérifier",true);add(controls,run,18);run.setOnClickListener(v->calculate());
        Button reset=button("Réinitialiser",false);add(controls,reset,8);reset.setOnClickListener(v->{drafts[selected]=null;rebuild();});
        add(output,text("02  ·  Résultat",18,ink,true),0);
        status=text("En attente de calcul",12,muted,true);add(output,status,16);
        result=text("—",36,gold,true);result.setTextIsSelectable(true);add(output,result,12);
        copy=button("Copier le résultat",false);copy.setOnClickListener(v->{if(validResult){((ClipboardManager)getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("Résultat",result.getText()));Toast.makeText(this,"Résultat copié",Toast.LENGTH_SHORT).show();}});add(output,copy,12);
        View line=new View(this);line.setBackgroundColor(border);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(1));lp.topMargin=dp(20);lp.bottomMargin=dp(20);output.addView(line,lp);
        add(output,text("Méthode de résolution",16,ink,true),0);method=text("",15,muted,false);method.setTextIsSelectable(true);add(output,method,8);
        add(output,text("Contrôle du calcul",16,ink,true),18);verification=text("",15,muted,false);verification.setTextIsSelectable(true);add(output,verification,8);
        scope=text("",12,muted,false);add(output,scope,18);
        add(content,text("Calculs déterministes · 7 instruments · Version locale expérimentale. Aucun modèle neuronal intégré.",12,muted,false),22);
        setContentView(root);root.requestApplyInsets();rebuild();if(recalc)calculate();
    }
    void choose(int index){if(index==selected)return;drafts[selected]=inputs();selected=index;rebuild();}
    void highlight(Button b,boolean active){
        b.setTextColor(active?gold:ink);b.setBackground(new RippleDrawable(ColorStateList.valueOf(light?0x22000000:0x22ffffff),shape(active?accent:field,active?gold:border,10),null));b.setSelected(active);
    }
    void invalidateResult(){
        if(building)return;validResult=false;status.setText("Paramètres à calculer");status.setTextColor(muted);result.setText("—");method.setText("La méthode apparaîtra après le calcul.");verification.setText("Aucun contrôle effectué.");scope.setText("");copy.setEnabled(false);copy.setAlpha(.45f);
    }
    void rebuild(){
        building=true;fields.clear();ops.clear();form.removeAllViews();
        for(int i=0;i<navigation.size();i++)highlight(navigation.get(i),i==selected);
        category.setText(CATEGORIES[selected]);title.setText(ScienceEngine.TOOLS[selected]);description.setText(DETAILS[selected]);formula.setText(FORMULAS[selected]);
        String[] labels=ScienceEngine.labels(selected),defaults=ScienceEngine.defaults(selected),values=drafts[selected];
        if(values==null||values.length!=labels.length)values=defaults;
        for(int i=0;i<labels.length;i++){
            if(selected==0&&i==2){
                operation=values[i];if(!operation.matches("[+*/-]"))operation="+";
                add(form,text("Opération",13,muted,true),12);LinearLayout bar=row();
                String[] names={"+","−","×","÷"},keys={"+","-","*","/"};
                for(int j=0;j<4;j++){final String key=keys[j];Button op=button(names[j],false);ops.add(op);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMarginEnd(dp(j==3?0:6));bar.addView(op,p);highlight(op,key.equals(operation));op.setOnClickListener(v->{operation=key;for(int k=0;k<4;k++)highlight(ops.get(k),keys[k].equals(operation));invalidateResult();});}
                add(form,bar,6);continue;
            }
            TextView label=text(labels[i],13,muted,true);add(form,label,12);
            EditText e=new EditText(this);e.setSingleLine(true);e.setTextColor(ink);e.setTextSize(18);e.setHintTextColor(muted);e.setPadding(dp(12),dp(10),dp(12),dp(10));e.setMinHeight(dp(50));e.setBackground(shape(field,border,10));
            e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});e.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);e.setText(values[i]);e.setId(View.generateViewId());label.setLabelFor(e.getId());add(form,e,6);fields.add(e);
            e.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int st,int c,int a){}public void onTextChanged(CharSequence s,int st,int before,int count){invalidateResult();}public void afterTextChanged(Editable x){}});
        }
        building=false;invalidateResult();
    }
    String[] inputs(){String[] values=new String[ScienceEngine.labels(selected).length];for(int i=0;i<fields.size();i++)values[i]=fields.get(i).getText().toString();if(selected==0)values[2]=operation;return values;}
    void calculate(){
        View focus=getCurrentFocus();if(focus!=null)((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(focus.getWindowToken(),0);
        try{
            ScienceEngine.Result r=ScienceEngine.solve(selected,inputs());validResult=true;status.setText("Calcul terminé · résultat exact");status.setTextColor(good);result.setText(r.value);method.setText(r.method);verification.setText(r.verification);scope.setText(r.scope);copy.setEnabled(true);copy.setAlpha(1f);
        }catch(IllegalArgumentException e){invalidateResult();status.setText("Paramètres invalides");status.setTextColor(warning);method.setText(e.getMessage());}
        catch(IllegalStateException e){invalidateResult();status.setText("Calcul non vérifié");status.setTextColor(warning);method.setText("Le contrôle interne a échoué.");}
    }
    @Override protected void onSaveInstanceState(Bundle out){
        drafts[selected]=inputs();out.putInt("tool",selected);out.putBoolean("valid",validResult);for(int i=0;i<7;i++)out.putStringArray("draft"+i,drafts[i]);super.onSaveInstanceState(out);
    }
}
