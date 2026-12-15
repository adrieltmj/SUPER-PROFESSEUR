package org.superprofesseur.local;

import java.util.Random;

/** Local practice only. Aggregate counts are not mastery certificates. */
public final class LocalLearning {
    private LocalLearning(){}
    public static final String[] TOPICS={"Calcul","Équations","Électricité"};
    public static final String[] TITLES={"Fractions et calcul","Équations affines","Énergie cinétique","Loi d'Ohm","Moyenne pondérée","Géométrie du pavé","Puissance électrique"};
    public static final String[] NOTES={
        "Une fraction représente un quotient. Pour additionner deux fractions, utilise un dénominateur commun, puis simplifie. Vérifie que le dénominateur n'est pas nul.",
        "Pour résoudre ax + b = c avec a non nul, soustrais b puis divise par a. Vérifie la solution en la substituant dans l'équation.",
        "En mécanique classique, E = mv²/2. Utilise la masse en kg et la vitesse en m/s. Cette expression ne s'applique pas au régime relativiste.",
        "Pour une résistance idéale, U = RI. La tension s'exprime en volts, la résistance en ohms et le courant en ampères. Ne dimensionne pas une installation réelle avec cette seule relation.",
        "Une moyenne pondérée tient compte des effectifs. Multiplie chaque moyenne par son effectif, additionne et divise par l'effectif total non nul.",
        "Pour un pavé droit, V = L × l × h et S = 2(Ll + Lh + lh). Toutes les longueurs doivent être exprimées dans la même unité.",
        "En courant continu idéal, P = UI. Avec U en volts et I en ampères, P est en watts. La sécurité électrique exige d'autres vérifications."
    };
    public static int recommend(int[] attempts){if(attempts==null||attempts.length!=3)throw new IllegalArgumentException();int best=0;for(int i=1;i<3;i++)if(attempts[i]<attempts[best])best=i;return best;}
    public static String[] exercise(int skill,Random r){
        int a=2+r.nextInt(18),b=2+r.nextInt(18),c=2+r.nextInt(18);
        switch(skill){
            case 0:return new String[]{a+" + "+b,String.valueOf(a+b),"Additionne les deux nombres."};
            case 1:return new String[]{"Résous "+a+"x + "+c+" = "+(a*b+c)+". Donne x.",String.valueOf(b),"Soustrais "+c+", puis divise par "+a+"."};
            case 2:return new String[]{"Résistance "+a+" Ω, courant "+b+" A. Tension en volts ?",String.valueOf(a*b),"U = R × I."};
            default:throw new IllegalArgumentException();
        }
    }
    public static boolean correct(String entered,String target){
        try{return ScienceEngine.Q.parse(entered).eq(ScienceEngine.Q.parse(target));}catch(IllegalArgumentException e){return false;}
    }
}
