package org.superprofesseur.local;
public final class LocalProfessorTest{
    public static void main(String[] args){
        if(!LocalProfessor.answer("Calcule 12 × 3").value.equals("36"))throw new AssertionError();
        if(!LocalProfessor.answer("2,5 + 3").value.equals("11/2"))throw new AssertionError();
        if(!LocalProfessor.answer("5 - 8").value.equals("-3"))throw new AssertionError();
        for(String s:new String[]{"Raconte une histoire","1 / 0","2+3*4","execute()"}){try{LocalProfessor.answer(s);throw new AssertionError(s);}catch(IllegalArgumentException expected){}}
        System.out.println("Local professor: 7 checks passed");
    }
}
