package org.superprofesseur.local;

import java.util.regex.Pattern;
import java.util.regex.Matcher;
import java.util.ArrayList;
import org.superprofesseur.local.ScienceEngine.Q;

/** Bounded spreadsheet, exact rational formulas. Never executes arbitrary code. */
public final class LocalSheet {
    private static final String CELL="[A-H](?:[1-9]|1[0-9]|20)";
    private static final Pattern REF=Pattern.compile("=("+CELL+")"), BINARY=Pattern.compile("=("+CELL+")([+*/-])("+CELL+")"),
        RANGE=Pattern.compile("=(SUM|MEAN|MIN|MAX)\\(("+CELL+"):("+CELL+")\\)");
    private final String[][] grid;
    private final Q[][] memo;
    private final boolean[][] active;
    private LocalSheet(String[][] cells){
        if(cells==null||cells.length<1||cells.length>20||cells[0]==null||cells[0].length<1||cells[0].length>8)throw new IllegalArgumentException("Tableau de 1 à 20 lignes et 1 à 8 colonnes.");
        int cols=cells[0].length;grid=new String[cells.length][cols];
        for(int r=0;r<cells.length;r++){
            if(cells[r]==null||cells[r].length!=cols)throw new IllegalArgumentException("Tableau non rectangulaire.");
            for(int c=0;c<cols;c++){String s=cells[r][c];if(s==null||s.length()<1||s.length()>64)throw new IllegalArgumentException("Cellule vide ou trop longue.");grid[r][c]=s;}
        }
        memo=new Q[grid.length][cols];active=new boolean[grid.length][cols];
    }
    private int[] coord(String ref){int r=Integer.parseInt(ref.substring(1))-1,c=ref.charAt(0)-'A';if(r>=grid.length||c>=grid[0].length)throw new IllegalArgumentException("Référence hors tableau.");return new int[]{r,c};}
    private Q ref(String s){int[] p=coord(s);return value(p[0],p[1]);}
    private static int compare(Q a,Q b){return a.n.multiply(b.d).compareTo(b.n.multiply(a.d));}
    private Q value(int r,int c){
        if(memo[r][c]!=null)return memo[r][c];if(active[r][c])throw new IllegalArgumentException("Référence circulaire.");active[r][c]=true;
        try{
            String s=grid[r][c];Q v;Matcher m;
            if(!s.startsWith("="))v=Q.parse(s);
            else if((m=REF.matcher(s)).matches())v=ref(m.group(1));
            else if((m=BINARY.matcher(s)).matches()){
                Q a=ref(m.group(1)),b=ref(m.group(3));
                switch(m.group(2)){case "+":v=a.add(b);break;case "-":v=a.sub(b);break;case "*":v=a.mul(b);break;default:v=a.div(b);}
            }else if((m=RANGE.matcher(s)).matches()){
                int[] a=coord(m.group(2)),b=coord(m.group(3));
                if(a[0]>b[0]||a[1]>b[1])throw new IllegalArgumentException("Plage inversée.");
                String op=m.group(1);v=null;int count=0;
                for(int i=a[0];i<=b[0];i++)for(int j=a[1];j<=b[1];j++){
                    Q x=value(i,j);count++;
                    if(v==null)v=x;
                    else if(op.equals("SUM")||op.equals("MEAN"))v=v.add(x);
                    else if((op.equals("MIN")&&compare(x,v)<0)||(op.equals("MAX")&&compare(x,v)>0))v=x;
                }
                if(op.equals("MEAN"))v=v.div(Q.integer(count));
            }else throw new IllegalArgumentException("Formule non prise en charge.");
            memo[r][c]=v;return v;
        }finally{active[r][c]=false;}
    }
    public static String[][] calculate(String[][] cells){
        LocalSheet s=new LocalSheet(cells);String[][] out=new String[cells.length][cells[0].length];
        for(int r=0;r<out.length;r++)for(int c=0;c<out[r].length;c++)out[r][c]=s.value(r,c).toString();
        return out;
    }
    public static String[][] parse(String text){
        if(text==null||text.length()>8000)throw new IllegalArgumentException("Tableau trop long.");
        String[] lines=text.replace("\r\n","\n").split("\n",-1);String[][] cells=new String[lines.length][];
        for(int r=0;r<lines.length;r++)cells[r]=lines[r].split("\t",-1);
        return new LocalSheet(cells).grid;
    }
    public static String encode(String[][] grid){
        LocalSheet s=new LocalSheet(grid);StringBuilder b=new StringBuilder();
        for(int r=0;r<s.grid.length;r++){if(r>0)b.append('\n');b.append(String.join("\t",s.grid[r]));}
        if(b.length()>8000)throw new IllegalArgumentException("Tableau trop long.");return b.toString();
    }
    public static double[] series(String[][] grid,int column){
        String[][] result=calculate(grid);if(column<0||column>=result[0].length)throw new IllegalArgumentException("Colonne inconnue.");
        LocalSheet s=new LocalSheet(grid);double[] values=new double[grid.length];
        for(int i=0;i<values.length;i++){Q q=s.value(i,column);double v=new java.math.BigDecimal(q.n).divide(new java.math.BigDecimal(q.d),java.math.MathContext.DECIMAL64).doubleValue();if(!Double.isFinite(v)||Math.abs(v)>1e12)throw new IllegalArgumentException("Valeur hors limites graphiques.");values[i]=v;}return values;
    }
}
