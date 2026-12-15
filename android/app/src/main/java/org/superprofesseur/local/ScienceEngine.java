package org.superprofesseur.local;

import java.math.BigInteger;

/** Small deterministic offline instruments. No arbitrary code, network or model runtime. */
public final class ScienceEngine {
    private ScienceEngine(){}
    public static final String[] TOOLS={"Arithmétique exacte","Équation ax + b = c","Énergie cinétique","Loi d'Ohm","Moyenne pondérée","Volume et surface","Puissance électrique"};
    private static final String[][] LABELS={
        {"a","b","Opération (+, -, *, /)"},{"a","b","c"},{"Masse (kg)","Vitesse (m/s)"},
        {"Résistance (Ω)","Courant (A)"},{"Effectif 1","Moyenne 1","Effectif 2","Moyenne 2"},
        {"Longueur (m)","Largeur (m)","Hauteur (m)"},{"Tension (V)","Courant (A)"}};
    private static final String[][] DEFAULTS={{"2/3","1/4","+"},{"2","3","11"},{"2","3"},{"4","2"},{"10","12","20","15"},{"2","3","4"},{"12","2"}};
    public static String[] labels(int tool){checkTool(tool);return LABELS[tool].clone();}
    public static String[] defaults(int tool){checkTool(tool);return DEFAULTS[tool].clone();}
    private static void checkTool(int tool){if(tool<0||tool>=TOOLS.length)throw new IllegalArgumentException("Instrument inconnu.");}
    static final class Q {
        final BigInteger n,d;
        Q(BigInteger n,BigInteger d){
            if(d.signum()==0)throw new IllegalArgumentException("Division par zéro.");
            if(d.signum()<0){n=n.negate();d=d.negate();}
            BigInteger g=n.gcd(d);this.n=n.divide(g);this.d=d.divide(g);
            if(this.n.bitLength()>1024||this.d.bitLength()>1024)throw new IllegalArgumentException("Limite de calcul atteinte.");
        }
        static Q integer(long x){return new Q(BigInteger.valueOf(x),BigInteger.ONE);}
        static Q parse(String value){
            if(value==null||value.length()>64)throw new IllegalArgumentException("Nombre trop long.");
            String s=value.trim().replace(',','.');
            if(s.matches("[+-]?\\d{1,30}/\\d{1,30}")){
                String[] p=s.split("/");return new Q(new BigInteger(p[0]),new BigInteger(p[1]));
            }
            if(!s.matches("[+-]?\\d{1,30}(\\.\\d{1,20})?"))throw new IllegalArgumentException("Nombre attendu : entier, décimal ou fraction.");
            int dot=s.indexOf('.');
            return dot<0?new Q(new BigInteger(s),BigInteger.ONE):new Q(new BigInteger(s.replace(".","")),BigInteger.TEN.pow(s.length()-dot-1));
        }
        Q add(Q b){return new Q(n.multiply(b.d).add(b.n.multiply(d)),d.multiply(b.d));}
        Q sub(Q b){return new Q(n.multiply(b.d).subtract(b.n.multiply(d)),d.multiply(b.d));}
        Q mul(Q b){return new Q(n.multiply(b.n),d.multiply(b.d));}
        Q div(Q b){return new Q(n.multiply(b.d),d.multiply(b.n));}
        boolean eq(Q b){return n.equals(b.n)&&d.equals(b.d);}
        void positive(){if(n.signum()<=0)throw new IllegalArgumentException("Une valeur strictement positive est requise.");}
        void nonnegative(){if(n.signum()<0)throw new IllegalArgumentException("Une valeur positive ou nulle est requise.");}
        @Override public String toString(){return d.equals(BigInteger.ONE)?n.toString():n+"/"+d;}
    }
    public static final class Result {
        public final String value,method,verification,scope;
        Result(String v,String m,String c,String s){value=v;method=m;verification=c;scope=s;}
    }
    public static Result solve(int tool,String[] input){
        checkTool(tool);
        if(input==null||input.length!=LABELS[tool].length)throw new IllegalArgumentException("Paramètres incomplets.");
        Q a=Q.parse(input[0]),b=Q.parse(input[1]),r;Q two=Q.integer(2);
        switch(tool){
            case 0:
                switch(input[2].trim()){
                    case "+":r=a.add(b);break;
                    case "-":r=a.sub(b);break;
                    case "*":r=a.mul(b);break;
                    case "/":r=a.div(b);break;
                    default:throw new IllegalArgumentException("Opération non prise en charge.");
                }
                return new Result(r.toString(),"Convertir les nombres en fractions, effectuer l'opération et réduire par le PGCD.","Fraction réduite : dénominateur positif.","Arithmétique rationnelle exacte.");
            case 1:{
                Q c=Q.parse(input[2]);
                if(a.n.signum()==0)return new Result(b.eq(c)?"Infinité de solutions":"Aucune solution","Si a = 0, vérifier b = c.","Comparaison exacte de b et c.","Équation affine réelle.");
                r=c.sub(b).div(a);
                if(!a.mul(r).add(b).eq(c))throw new IllegalStateException("Vérification interne échouée.");
                return new Result("x = "+r,"Soustraire b des deux côtés, puis diviser par a.","Substitution exacte : ax + b = "+c,"Équation affine réelle.");
            }
            case 2:
                a.positive();b.nonnegative();r=a.mul(b).mul(b).div(two);
                return new Result(r+" J","E = mv²/2. Mettre la vitesse au carré, multiplier par la masse, diviser par 2.","2E = "+r.mul(two)+" = mv².","Mécanique classique, vitesse scalaire.");
            case 3:
                a.positive();b.nonnegative();r=a.mul(b);
                return new Result(r+" V","U = R × I.","U/R = "+r.div(a)+" A.","Résistance idéale, courant continu.");
            case 4:{
                Q c=Q.parse(input[2]),d=Q.parse(input[3]);a.positive();c.positive();
                if(!a.d.equals(BigInteger.ONE)||!c.d.equals(BigInteger.ONE))throw new IllegalArgumentException("Effectifs entiers requis.");
                Q sum=a.mul(b).add(c.mul(d));r=sum.div(a.add(c));
                return new Result(r.toString(),"Multiplier chaque moyenne par son effectif, additionner puis diviser par l'effectif total.","Moyenne × effectif total = "+r.mul(a.add(c))+". Somme pondérée = "+sum+".","Moyenne arithmétique de deux groupes.");
            }
            case 5:{
                Q c=Q.parse(input[2]);a.positive();b.positive();c.positive();
                Q volume=a.mul(b).mul(c),surface=two.mul(a.mul(b).add(a.mul(c)).add(b.mul(c)));
                return new Result("V = "+volume+" m³\nS = "+surface+" m²","V = L × l × h ; S = 2(Ll + Lh + lh).","Somme exacte des trois paires de faces.","Pavé droit idéal ; pas de certification industrielle.");
            }
            case 6:
                a.nonnegative();b.nonnegative();r=a.mul(b);
                return new Result(r+" W","P = U × I.","Produit exact en watts.","Courant continu idéal ; pas de dimensionnement de sécurité.");
            default:throw new IllegalArgumentException("Instrument inconnu.");
        }
    }
}
