package org.superprofesseur.local;

/** Bounded ideal thermal model and exact box geometry. */
public final class LocalLab{
    private LocalLab(){}
    static double number(String s,double lo,double hi){
        ScienceEngine.Q q=ScienceEngine.Q.parse(s);double d=q.n.doubleValue()/q.d.doubleValue();
        if(!Double.isFinite(d)||d<lo||d>hi)throw new IllegalArgumentException("Paramètre hors limites : "+lo+" à "+hi);
        return d;
    }
    public static double[] thermal(String initial,String ambient,String tau,String duration){
        double a=number(initial,0,2000),b=number(ambient,0,2000),k=number(tau,.01,10000),t=number(duration,.01,10000);
        double[] out=new double[129];for(int i=0;i<out.length;i++)out[i]=b+(a-b)*Math.exp(-t*i/128/k);return out;
    }
    public static double[] box(String l,String w,String h){
        return new double[]{number(l,.001,100000),number(w,.001,100000),number(h,.001,100000)};
    }
}
