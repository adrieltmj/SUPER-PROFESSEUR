package org.superprofesseur.local;
import java.util.Arrays;
public final class BackupCipherTest{
 public static void main(String[] args)throws Exception{
  char[] pass="long test phrase 123".toCharArray();byte[] p={1,2,3};byte[] a=BackupCipher.encrypt(p,pass);
  if(!Arrays.equals(p,BackupCipher.decrypt(a,pass))||Arrays.equals(a,BackupCipher.encrypt(p,pass)))throw new AssertionError();
  try{BackupCipher.decrypt(a,"wrong password 123".toCharArray());throw new AssertionError();}catch(javax.crypto.AEADBadTagException expected){}
  a[a.length-1]^=1;try{BackupCipher.decrypt(a,pass);throw new AssertionError();}catch(javax.crypto.AEADBadTagException expected){}
  System.out.println("Encrypted backup envelope checks passed");
 }
}
