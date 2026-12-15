package org.superprofesseur.local;
public final class LocalSheetTest {
 static void invalid(String[][] x){try{LocalSheet.calculate(x);throw new AssertionError("invalid accepted");}catch(IllegalArgumentException expected){}}
 public static void main(String[] args){
  String[][] x={{"1/3","2/3","=A1+B1"},{"2","3","=MEAN(A1:B2)"},{"=SUM(A1:B2)","=MIN(A1:B2)","=MAX(A1:B2)"}};
  String[][] r=LocalSheet.calculate(x);
  if(!r[0][2].equals("1")||!r[1][2].equals("3/2")||!r[2][0].equals("6")||!r[2][1].equals("1/3")||!r[2][2].equals("3"))throw new AssertionError();
  if(!java.util.Arrays.deepEquals(x,LocalSheet.parse(LocalSheet.encode(x))))throw new AssertionError();
  if(Math.abs(LocalSheet.series(x,0)[0]-1.0/3)>1e-14)throw new AssertionError();
  invalid(new String[][]{{"=A1"}});invalid(new String[][]{{"=B1","=A1"}});invalid(new String[][]{{"=H20"}});invalid(new String[][]{{"1","0","=A1/B1"}});invalid(new String[][]{{"=EXEC()"}});invalid(new String[][]{{"1"},{"2","3"}});
  System.out.println("LocalSheet exact formula and rejection tests passed");
 }
}
