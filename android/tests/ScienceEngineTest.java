package org.superprofesseur.local;

public final class ScienceEngineTest {
    static void equal(String expected,String actual){if(!expected.equals(actual))throw new AssertionError(expected+" != "+actual);}
    static void solve(int tool,String expected,String... values){equal(expected,ScienceEngine.solve(tool,values).value);}
    static void invalid(int tool,String... values){
        try{ScienceEngine.solve(tool,values);throw new AssertionError("Invalid inputs accepted");}catch(IllegalArgumentException expected){}
    }
    public static void main(String[] args){
        solve(0,"11/12","2/3","1/4","+");
        solve(0,"-1/2","1","3/2","-");
        solve(0,"1/2","0,25","2","*");
        solve(0,"8/3","2/3","1/4","/");
        solve(1,"x = 4","2","3","11");
        solve(1,"Infinité de solutions","0","3","3");
        solve(1,"Aucune solution","0","3","4");
        solve(2,"9 J","2","3");
        solve(3,"8 V","4","2");
        solve(4,"14","10","12","20","15");
        solve(5,"V = 24 m³\nS = 52 m²","2","3","4");
        solve(6,"24 W","12","2");
        invalid(0,"1","0","/");invalid(0,"1e100","2","+");invalid(0,"1/0","1","+");
        invalid(2,"-2","3");invalid(4,"1/2","12","20","15");invalid(5,"0","3","4");invalid(0,"1","2","exec");
        System.out.println("18 deterministic offline checks passed");
    }
}
