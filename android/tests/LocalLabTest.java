package org.superprofesseur.local;
public final class LocalLabTest{
 public static void main(String[] args){
  double[] a=LocalLab.thermal("350","293","10","10");
  if(a.length!=129||a[0]!=350||Math.abs(a[128]-(293+57/Math.E))>1e-10)throw new AssertionError();
  if(LocalLab.box("100","60","40")[1]!=60)throw new AssertionError();
  try{LocalLab.thermal("350","293","0","10");throw new AssertionError();}catch(IllegalArgumentException expected){}
  try{LocalLab.box("-1","2","3");throw new AssertionError();}catch(IllegalArgumentException expected){}
  System.out.println("Local ideal thermal and geometry tests passed");
 }
}
