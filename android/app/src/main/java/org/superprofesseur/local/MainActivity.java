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
    int bg,panel,ink,muted,border,field,gold,accent,good,warning;
    private boolean light,wide,dual,validResult=false,building=false;
    private int selected=0;
    private String operation="+";
    private final String[][] drafts=new String[7][];
    private final ArrayList<EditText> fields=new ArrayList<>();
    private final ArrayList<Button> navigation=new ArrayList<>(),ops=new ArrayList<>();
    private LinearLayout form,content,homePage,professorPage,instrumentPage,learningPage,libraryPage,labPage,designPage,projectPage,historyPage,systemPage,updatePage;
    private UpdatePanel updates;
    private TextView historySummary,historyList;
    private ScrollView workspaceScroll;
    private ProjectPanel projects;
    private String[] exercise;
    private int exerciseSkill;
    private boolean assisted;
    private TextView learningQuestion,learningFeedback,learningSummary;
    private EditText learningAnswer;
    private Button learningCheck,learningHint;
    private final int[] practiceAttempts=new int[3],practiceCorrect=new int[3];
    private View instrumentNavigation;
    private int screen=0;
    private final ArrayList<Button> screenButtons=new ArrayList<>();
    private EditText question;
    private LinearLayout dialogue;
    private final ArrayList<String> exchanges=new ArrayList<>();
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
            screen=Math.max(0,Math.min(10,state.getInt("screen",0)));
            exercise=state.getStringArray("exercise");exerciseSkill=state.getInt("exerciseSkill",0);assisted=state.getBoolean("assisted",false);
            ArrayList<String> previous=state.getStringArrayList("exchanges");if(previous!=null)exchanges.addAll(previous);
        }
        for(int i=0;i<3;i++){practiceAttempts[i]=getPreferences(MODE_PRIVATE).getInt("attempt"+i,0);practiceCorrect[i]=getPreferences(MODE_PRIVATE).getInt("correct"+i,0);}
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
        LinearLayout topNav=row();topNav.setPadding(dp(12),dp(8),dp(12),dp(8));
        String[] spaces={"Accueil","Professeur","Instruments","Apprentissage","Bibliothèque","Laboratoire","Conception 3D","Projets","Historique","Ressources et IA","Mises à jour"};
        for(int i=0;i<spaces.length;i++){final int index=i;Button b=button(spaces[i],false);screenButtons.add(b);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-2,-2);p.setMarginEnd(dp(i==10?0:6));topNav.addView(b,p);b.setOnClickListener(v->showScreen(index));}
        HorizontalScrollView spacesScroll=new HorizontalScrollView(this);spacesScroll.setHorizontalScrollBarEnabled(false);spacesScroll.addView(topNav);root.addView(spacesScroll,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout body=wide?row():col();body.setGravity(Gravity.TOP);
        root.addView(body,new LinearLayout.LayoutParams(-1,0,1));
        if(wide){
            ScrollView navScroll=new ScrollView(this);navScroll.setFillViewport(true);navScroll.setBackgroundColor(panel);
            LinearLayout rail=col();rail.setPadding(dp(12),dp(20),dp(12),dp(20));navScroll.addView(rail);
            TextView label=text("INSTRUMENTS",11,muted,true);label.setLetterSpacing(.12f);label.setPadding(dp(8),0,0,0);add(rail,label,0);
            for(int i=0;i<7;i++){final int index=i;Button n=button(MARKS[i]+"   "+ScienceEngine.TOOLS[i],false);n.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);n.setOnClickListener(v->choose(index));navigation.add(n);add(rail,n,7);}
            add(rail,text("7 instruments locaux\nAucun serveur requis",12,muted,false),24);
            instrumentNavigation=navScroll;body.addView(navScroll,new LinearLayout.LayoutParams(dp(218),-1));
        }else{
            HorizontalScrollView nav=new HorizontalScrollView(this);nav.setHorizontalScrollBarEnabled(false);LinearLayout chips=row();chips.setPadding(dp(14),dp(10),dp(14),dp(10));
            for(int i=0;i<7;i++){final int index=i;Button n=button(MARKS[i]+"  "+ScienceEngine.TOOLS[i],false);n.setOnClickListener(v->choose(index));navigation.add(n);LinearLayout.LayoutParams np=new LinearLayout.LayoutParams(-2,-2);np.setMarginEnd(dp(8));chips.addView(n,np);}
            nav.addView(chips);instrumentNavigation=nav;body.addView(nav,new LinearLayout.LayoutParams(-1,-2));
        }
        ScrollView scroll=new ScrollView(this);workspaceScroll=scroll;scroll.setFillViewport(true);content=col();int pad=wide?24:16;content.setPadding(dp(pad),dp(pad),dp(pad),dp(pad));scroll.addView(content);
        body.addView(scroll,wide?new LinearLayout.LayoutParams(0,-1,1):new LinearLayout.LayoutParams(-1,0,1));
        homePage=col();add(content,homePage,0);buildHome();
        professorPage=col();add(content,professorPage,0);buildProfessor(state);
        learningPage=col();add(content,learningPage,0);buildLearning(state);
        libraryPage=col();add(content,libraryPage,0);buildLibrary();
        labPage=col();add(content,labPage,0);buildLab(false);
        designPage=col();add(content,designPage,0);buildLab(true);
        projectPage=col();add(content,projectPage,0);projects=new ProjectPanel(this,projectPage,state);
        historyPage=col();add(content,historyPage,0);buildHistory();
        systemPage=col();add(content,systemPage,0);buildSystem();
        updatePage=col();add(content,updatePage,0);updates=new UpdatePanel(this,updatePage);
        instrumentPage=col();add(content,instrumentPage,0);
        category=text("",12,gold,true);category.setLetterSpacing(.10f);add(instrumentPage,category,0);
        title=text("",wide?30:25,ink,true);add(instrumentPage,title,8);
        description=text("",15,muted,false);add(instrumentPage,description,8);
        LinearLayout workspace=dual?row():col();workspace.setGravity(Gravity.TOP);add(instrumentPage,workspace,20);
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
        add(instrumentPage,text("Calculs déterministes · 7 instruments · Version locale expérimentale. Aucun modèle neuronal intégré.",12,muted,false),22);
        setContentView(root);root.requestApplyInsets();rebuild();if(recalc)calculate();showScreen(screen);
    }
    void showScreen(int next){
        screen=next;
        homePage.setVisibility(next==0?View.VISIBLE:View.GONE);
        professorPage.setVisibility(next==1?View.VISIBLE:View.GONE);
        instrumentPage.setVisibility(next==2?View.VISIBLE:View.GONE);
        learningPage.setVisibility(next==3?View.VISIBLE:View.GONE);
        libraryPage.setVisibility(next==4?View.VISIBLE:View.GONE);
        labPage.setVisibility(next==5?View.VISIBLE:View.GONE);
        designPage.setVisibility(next==6?View.VISIBLE:View.GONE);
        projectPage.setVisibility(next==7?View.VISIBLE:View.GONE);
        historyPage.setVisibility(next==8?View.VISIBLE:View.GONE);
        systemPage.setVisibility(next==9?View.VISIBLE:View.GONE);
        updatePage.setVisibility(next==10?View.VISIBLE:View.GONE);
        if(next==8)refreshHistory();
        if(workspaceScroll!=null)workspaceScroll.scrollTo(0,0);
        instrumentNavigation.setVisibility(next==2?View.VISIBLE:View.GONE);
        for(int i=0;i<screenButtons.size();i++)highlight(screenButtons.get(i),i==next);
    }
    void buildHome(){
        add(homePage,text("ESPACE INTELLECTUEL",12,gold,true),0);
        add(homePage,text("Que souhaites-tu comprendre aujourd’hui ?",wide?34:27,ink,true),10);
        add(homePage,text("Explore les méthodes, résous un problème et développe tes connaissances.",16,muted,false),12);
        LinearLayout spaces=col();card(spaces);add(homePage,spaces,24);
        add(spaces,text("Le professeur",22,ink,true),0);add(spaces,text("Questions de calcul simples et explications locales.",14,muted,false),8);
        Button ask=button("Poser une question",false);add(spaces,ask,14);ask.setOnClickListener(v->showScreen(1));
        LinearLayout lab=col();card(lab);add(homePage,lab,16);
        add(lab,text("Atelier scientifique",22,ink,true),0);add(lab,text("Sept instruments exacts : mathématiques, physique, statistiques et géométrie.",14,muted,false),8);
        Button tools=button("Ouvrir les instruments",false);add(lab,tools,14);tools.setOnClickListener(v->showScreen(2));
        LinearLayout learn=col();card(learn);add(homePage,learn,16);add(learn,text("Apprentissage",22,ink,true),0);add(learn,text("Exercices locaux et suivi des tentatives.",14,muted,false),8);Button lb=button("Commencer à apprendre",false);add(learn,lb,12);lb.setOnClickListener(v->showScreen(3));
        LinearLayout lib=col();card(lib);add(homePage,lib,16);add(lib,text("Bibliothèque",22,ink,true),0);add(lib,text("Sept fiches de référence locales.",14,muted,false),8);Button rb=button("Explorer les fiches",false);add(lib,rb,12);rb.setOnClickListener(v->showScreen(4));
        Button sim=button("Laboratoire · Simulation thermique",false);add(homePage,sim,16);sim.setOnClickListener(v->showScreen(5));
        Button cad=button("Conception · Dessin et rotation 3D",false);add(homePage,cad,8);cad.setOnClickListener(v->showScreen(6));
        Button project=button("Projets · Documents et tableur",false);add(homePage,project,8);project.setOnClickListener(v->showScreen(7));
        Button hist=button("Historique · Mon apprentissage",false);add(homePage,hist,8);hist.setOnClickListener(v->showScreen(8));
        Button sys=button("Ressources et intelligence",false);add(homePage,sys,8);sys.setOnClickListener(v->showScreen(9));
        Button upd=button("Mises à jour et sauvegardes",false);add(homePage,upd,8);upd.setOnClickListener(v->showScreen(10));
        add(homePage,text("Mode autonome hors ligne. Aucun modèle neuronal embarqué.",13,muted,false),20);
    }
    void buildProfessor(Bundle state){
        add(professorPage,text("LOGOS · ASSISTANT LOCAL",12,gold,true),0);
        add(professorPage,text("Le professeur",30,ink,true),8);
        add(professorPage,text("Question de calcul simple, sans modèle neuronal. Chaque question est indépendante.",15,muted,false),8);
        LinearLayout box=col();card(box);add(professorPage,box,18);
        question=new EditText(this);question.setTextColor(ink);question.setHintTextColor(muted);question.setTextSize(17);question.setHint("Ex. Calcule 12 × 3");question.setFilters(new InputFilter[]{new InputFilter.LengthFilter(300)});question.setBackground(shape(field,border,10));question.setPadding(dp(12),dp(12),dp(12),dp(12));question.setMinHeight(dp(58));if(state!=null)question.setText(state.getString("question",""));add(box,question,0);
        Button send=button("Envoyer",false);add(box,send,12);
        dialogue=col();add(professorPage,dialogue,16);
        for(String exchange:exchanges)appendDialogue(exchange);
        send.setOnClickListener(v->{
            String q=question.getText().toString().trim();if(q.isEmpty())return;
            String message;
            try{ScienceEngine.Result r=LocalProfessor.answer(q);message="Toi : "+q+"\n\nProfesseur : "+r.value+"\n"+r.method+"\n"+r.verification;}
            catch(IllegalArgumentException e){message="Toi : "+q+"\n\nLimite du moteur : "+e.getMessage();}
            exchanges.add(message);while(exchanges.size()>10){exchanges.remove(0);dialogue.removeViewAt(0);}appendDialogue(message);question.setText("");
        });
        Button clear=button("Effacer les échanges",false);add(professorPage,clear,12);clear.setOnClickListener(v->{exchanges.clear();dialogue.removeAllViews();question.setText("");});
    }
    void buildLab(boolean geometry){
        LinearLayout page=geometry?designPage:labPage;
        add(page,text("COSMOS",12,gold,true),0);add(page,text(geometry?"Dessin et représentation 3D":"Laboratoire thermique",wide?32:26,ink,true),8);
        add(page,text(geometry?"Pavé droit paramétrique, vues de face, dessus, droite et rotation filaire.":"Relaxation idéale vers une température ambiante constante.",15,muted,false),8);
        String[] names=geometry?new String[]{"Longueur (mm)","Largeur (mm)","Hauteur (mm)"}:new String[]{"Température initiale (K)","Température ambiante (K)","Constante de temps (s)","Durée (s)"};
        String[] defaults=geometry?new String[]{"100","60","40"}:new String[]{"350","293","10","30"};
        LinearLayout c=col();card(c);add(page,c,16);
        EditText[] values=new EditText[names.length];
        for(int i=0;i<names.length;i++){add(c,text(names[i],14,muted,true),12);EditText e=new EditText(this);e.setTextColor(ink);e.setSingleLine(true);e.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});e.setText(defaults[i]);e.setContentDescription(names[i]);e.setBackground(shape(field,border,10));e.setPadding(dp(12),dp(10),dp(12),dp(10));add(c,e,6);values[i]=e;}
        Button run=button(geometry?"Construire":"Simuler",true);add(c,run,14);
        LabPreview preview=new LabPreview(this);LinearLayout.LayoutParams pp=new LinearLayout.LayoutParams(-1,dp(340));pp.topMargin=dp(16);page.addView(preview,pp);
        if(geometry){add(page,text("Rotation",14,muted,true),10);SeekBar angle=new SeekBar(this);angle.setMax(360);angle.setProgress(35);angle.setContentDescription("Rotation du pavé");add(page,angle,6);angle.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){public void onProgressChanged(SeekBar b,int value,boolean user){preview.rotation(value);}public void onStartTrackingTouch(SeekBar b){}public void onStopTrackingTouch(SeekBar b){}});}
        TextView report=text("Prêt à calculer.",14,muted,false);add(page,report,12);
        for(EditText e:values)e.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int st,int count,int after){}public void onTextChanged(CharSequence s,int st,int before,int count){preview.setVisibility(View.INVISIBLE);report.setText("Paramètres modifiés.");}public void afterTextChanged(Editable e){}});
        run.setOnClickListener(v->{try{String a=values[0].getText().toString(),b=values[1].getText().toString(),d=values[2].getText().toString();
            if(geometry){double[] dims=LocalLab.box(a,b,d);preview.geometry(dims);report.setText(ScienceEngine.solve(5,new String[]{a,b,d}).value.replace("m³","mm³").replace("m²","mm²")+"\nGéométrie idéale ; aucune qualification industrielle.");}
            else{double[] r=LocalLab.thermal(a,b,d,values[3].getText().toString());preview.curve(r);report.setText(String.format(java.util.Locale.FRANCE,"Température finale : %.3f K. Modèle idéal non validé physiquement.",r[r.length-1]));}
            preview.setVisibility(View.VISIBLE);
        }catch(IllegalArgumentException ex){preview.setVisibility(View.INVISIBLE);report.setText(ex.getMessage());}});
    }
    void buildHistory(){
        add(historyPage,text("ATHENA · MÉMOIRE PÉDAGOGIQUE",12,gold,true),0);add(historyPage,text("Mon parcours",28,ink,true),8);
        add(historyPage,text("Compteurs locaux et trente dernières tentatives. Aucune question personnelle enregistrée ici. Les données ne sont pas chiffrées.",14,muted,false),8);
        historySummary=text("",15,ink,false);add(historyPage,historySummary,16);
        historyList=text("",14,muted,false);historyList.setTextIsSelectable(true);add(historyPage,historyList,14);
        Button erase=button("Effacer le suivi pédagogique",false);add(historyPage,erase,16);
        erase.setOnClickListener(v->new android.app.AlertDialog.Builder(this).setMessage("Effacer les compteurs et l’historique local ?").setNegativeButton("Annuler",null).setPositiveButton("Effacer",(d,w)->{
            android.content.SharedPreferences.Editor e=getPreferences(MODE_PRIVATE).edit().remove("practiceHistory");
            for(int i=0;i<3;i++){practiceAttempts[i]=practiceCorrect[i]=0;e.remove("attempt"+i).remove("correct"+i);}e.apply();
            exercise=null;learningAnswer.setText("");learningFeedback.setText("");renderLearning();refreshHistory();
        }).show());
    }
    void refreshHistory(){
        StringBuilder summary=new StringBuilder(),list=new StringBuilder();
        for(int i=0;i<3;i++)summary.append(LocalLearning.TOPICS[i]).append(" : ").append(practiceCorrect[i]).append(" réussite(s) sans indice / ").append(practiceAttempts[i]).append(" tentative(s)\n");
        historySummary.setText(summary.toString());
        String stored=getPreferences(MODE_PRIVATE).getString("practiceHistory","");
        for(String event:stored.split("\n")){
            String[] p=event.split("\\|");if(p.length!=4)continue;
            try{int skill=Integer.parseInt(p[1]);if(skill<0||skill>=3)continue;
                list.append(java.text.DateFormat.getDateTimeInstance().format(new java.util.Date(Long.parseLong(p[0])))).append(" · ").append(LocalLearning.TOPICS[skill]).append(" · ").append(p[2].equals("1")?"Correct":"À revoir").append(p[3].equals("1")?" · Assisté":" · Sans indice").append("\n");
            }catch(NumberFormatException ignored){}
        }
        historyList.setText(list.length()==0?"Aucune tentative récente enregistrée.":list.toString());
    }
    void buildSystem(){
        add(systemPage,text("TITAN · SAPIENS",12,gold,true),0);add(systemPage,text("Ressources et intelligence",28,ink,true),8);
        add(systemPage,text("Diagnostic ponctuel de cet appareil. Aucun modèle neuronal n’est intégré. GPU et NPU non qualifiés.",14,muted,false),8);
        TextView report=text("",16,ink,false);report.setTextIsSelectable(true);add(systemPage,report,18);
        Runnable probe=()->{
            android.app.ActivityManager am=(android.app.ActivityManager)getSystemService(ACTIVITY_SERVICE);android.app.ActivityManager.MemoryInfo m=new android.app.ActivityManager.MemoryInfo();am.getMemoryInfo(m);
            report.setText("Android "+android.os.Build.VERSION.RELEASE+"\nArchitecture : "+String.join(", ",android.os.Build.SUPPORTED_ABIS)+"\nProcesseurs visibles : "+Runtime.getRuntime().availableProcessors()+"\nRAM totale : "+(m.totalMem/1048576)+" Mio\nRAM disponible : "+(m.availMem/1048576)+" Mio\nMémoire maximale JVM : "+(Runtime.getRuntime().maxMemory()/1048576)+" Mio\nPression mémoire : "+(m.lowMemory?"élevée":"non signalée")+"\n\nMoteur déterministe local ; aucun téléchargement ni entraînement automatique.");
        };
        Button refresh=button("Actualiser le diagnostic",false);add(systemPage,refresh,12);refresh.setOnClickListener(v->probe.run());probe.run();
    }
    void buildLearning(Bundle state){
        add(learningPage,text("ATHENA · APPRENTISSAGE",12,gold,true),0);
        add(learningPage,text("Apprendre à ton rythme",wide?32:26,ink,true),8);
        add(learningPage,text("Trois compétences locales. Le suivi ne certifie pas la maîtrise.",15,muted,false),8);
        learningSummary=text("",14,muted,false);add(learningPage,learningSummary,14);
        Button next=button("Exercice recommandé",false);add(learningPage,next,16);
        LinearLayout c=col();card(c);add(learningPage,c,16);
        learningQuestion=text("",20,ink,true);add(c,learningQuestion,0);
        learningAnswer=new EditText(this);learningAnswer.setTextColor(ink);learningAnswer.setHintTextColor(muted);learningAnswer.setHint("Réponse numérique");learningAnswer.setContentDescription("Réponse numérique");learningAnswer.setSingleLine(true);learningAnswer.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});learningAnswer.setBackground(shape(field,border,10));learningAnswer.setPadding(dp(12),dp(12),dp(12),dp(12));add(c,learningAnswer,14);
        learningCheck=button("Vérifier ma réponse",true);add(c,learningCheck,12);
        learningHint=button("Demander un indice",false);add(c,learningHint,8);
        learningFeedback=text("",15,muted,false);add(c,learningFeedback,12);
        next.setOnClickListener(v->{
            if(exercise!=null){Toast.makeText(this,"Termine l'exercice en cours.",Toast.LENGTH_SHORT).show();return;}
            exerciseSkill=LocalLearning.recommend(practiceAttempts);exercise=LocalLearning.exercise(exerciseSkill,new java.security.SecureRandom());assisted=false;learningFeedback.setText("");learningAnswer.setText("");renderLearning();
        });
        learningHint.setOnClickListener(v->{if(exercise!=null){assisted=true;learningFeedback.setText("Indice : "+exercise[2]+" (tentative assistée)");}});
        learningCheck.setOnClickListener(v->{
            if(exercise==null||learningAnswer.getText().toString().trim().isEmpty())return;
            boolean ok=LocalLearning.correct(learningAnswer.getText().toString(),exercise[1]);
            if(practiceAttempts[exerciseSkill]<1000000){practiceAttempts[exerciseSkill]++;if(ok&&!assisted)practiceCorrect[exerciseSkill]++;}
            android.content.SharedPreferences prefs=getPreferences(MODE_PRIVATE);
            String event=System.currentTimeMillis()+"|"+exerciseSkill+"|"+(ok?1:0)+"|"+(assisted?1:0);
            String previous=prefs.getString("practiceHistory","");String[] history=(event+"\n"+previous).split("\n");
            String recent=String.join("\n",java.util.Arrays.copyOf(history,Math.min(30,history.length)));
            prefs.edit().putInt("attempt"+exerciseSkill,practiceAttempts[exerciseSkill]).putInt("correct"+exerciseSkill,practiceCorrect[exerciseSkill]).putString("practiceHistory",recent).apply();
            learningFeedback.setText((ok?"Correct.":"Réponse attendue : "+exercise[1])+"\nMéthode : "+exercise[2]+(assisted?"\nTentative assistée.":""));
            exercise=null;renderLearning();
        });
        renderLearning();
        if(state!=null){learningAnswer.setText(state.getString("learningAnswer",""));learningFeedback.setText(state.getString("learningFeedback",""));}
    }
    void renderLearning(){
        StringBuilder counts=new StringBuilder();for(int i=0;i<3;i++){if(i>0)counts.append("\n");counts.append(LocalLearning.TOPICS[i]).append(" : ").append(practiceCorrect[i]).append(" réussite(s) sans indice / ").append(practiceAttempts[i]).append(" tentative(s)");}
        learningSummary.setText(counts);learningQuestion.setText(exercise==null?"Choisis un exercice recommandé.":exercise[0]);learningAnswer.setEnabled(exercise!=null);learningCheck.setEnabled(exercise!=null);learningHint.setEnabled(exercise!=null);
    }
    void buildLibrary(){
        add(libraryPage,text("ALEXANDRIA · BIBLIOTHÈQUE",12,gold,true),0);
        add(libraryPage,text("Explorer les connaissances",wide?32:26,ink,true),8);
        add(libraryPage,text("Sept fiches locales originales, non validées par une expertise indépendante.",14,muted,false),8);
        EditText search=new EditText(this);search.setSingleLine(true);search.setTextColor(ink);search.setHintTextColor(muted);search.setHint("Rechercher une fiche");search.setContentDescription("Rechercher une fiche");search.setFilters(new InputFilter[]{new InputFilter.LengthFilter(80)});search.setBackground(shape(field,border,10));search.setPadding(dp(12),dp(12),dp(12),dp(12));add(libraryPage,search,16);
        LinearLayout list=col();add(libraryPage,list,12);
        Runnable filter=()->{
            list.removeAllViews();String q=search.getText().toString().trim().toLowerCase(java.util.Locale.FRENCH);
            for(int i=0;i<LocalLearning.TITLES.length;i++){
                if(!(LocalLearning.TITLES[i]+" "+LocalLearning.NOTES[i]).toLowerCase(java.util.Locale.FRENCH).contains(q))continue;
                LinearLayout card=col();card(card);add(list,card,10);add(card,text(LocalLearning.TITLES[i],19,ink,true),0);add(card,text(LocalLearning.NOTES[i],15,muted,false),10);
            }
            if(list.getChildCount()==0)add(list,text("Aucune fiche correspondante.",15,muted,false),0);
        };
        search.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int st,int c,int a){}public void onTextChanged(CharSequence s,int st,int before,int count){filter.run();}public void afterTextChanged(Editable x){}});
        filter.run();
    }
    void appendDialogue(String message){LinearLayout c=col();card(c);TextView t=text(message,16,ink,false);t.setTextIsSelectable(true);add(c,t,0);add(dialogue,c,10);}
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
    @Override protected void onActivityResult(int request,int result,android.content.Intent data){super.onActivityResult(request,result,data);if(updates!=null)updates.result(request,result,data);}
    @Override protected void onDestroy(){if(updates!=null)updates.close();if(projects!=null)projects.close();super.onDestroy();}
    @Override protected void onSaveInstanceState(Bundle out){
        if(projects!=null)projects.state(out);
        drafts[selected]=inputs();out.putInt("tool",selected);out.putBoolean("valid",validResult);out.putInt("screen",screen);out.putStringArrayList("exchanges",exchanges);out.putString("question",question.getText().toString());out.putStringArray("exercise",exercise);out.putInt("exerciseSkill",exerciseSkill);out.putBoolean("assisted",assisted);out.putString("learningAnswer",learningAnswer.getText().toString());out.putString("learningFeedback",learningFeedback.getText().toString());for(int i=0;i<7;i++)out.putStringArray("draft"+i,drafts[i]);super.onSaveInstanceState(out);
    }
}
