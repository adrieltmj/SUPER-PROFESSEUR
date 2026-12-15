package org.superprofesseur.local;

import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/** Portable encrypted envelope, fixed version and KDF cost. */
public final class BackupCipher {
    private static final byte[] MAGIC="SP-DOCS-AESGCM-1\n".getBytes(StandardCharsets.US_ASCII);
    public static final int MAX=2*1024*1024;
    private BackupCipher(){}
    private static Cipher cipher(int mode,char[] password,byte[] salt,byte[] nonce)throws Exception{
        if(password==null||password.length<12||password.length>128)throw new IllegalArgumentException("Phrase secrète de 12 à 128 caractères requise.");
        PBEKeySpec spec=new PBEKeySpec(password,salt,600000,256);byte[] key=null;
        try{key=SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
            Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(mode,new SecretKeySpec(key,"AES"),new GCMParameterSpec(128,nonce));c.updateAAD(MAGIC);return c;
        }finally{spec.clearPassword();if(key!=null)Arrays.fill(key,(byte)0);}
    }
    public static byte[] encrypt(byte[] plain,char[] password)throws Exception{
        if(plain==null||plain.length<1||plain.length>MAX)throw new IllegalArgumentException("Taille de sauvegarde invalide.");
        SecureRandom r=new SecureRandom();byte[] salt=new byte[16],nonce=new byte[12];r.nextBytes(salt);r.nextBytes(nonce);
        byte[] enc=cipher(Cipher.ENCRYPT_MODE,password,salt,nonce).doFinal(plain);
        return java.nio.ByteBuffer.allocate(MAGIC.length+28+enc.length).put(MAGIC).put(salt).put(nonce).put(enc).array();
    }
    public static byte[] decrypt(byte[] raw,char[] password)throws Exception{
        int start=MAGIC.length+28;
        if(raw==null||raw.length<=start+16||raw.length>MAX+start+16||!Arrays.equals(MAGIC,Arrays.copyOf(raw,MAGIC.length)))throw new IllegalArgumentException("Format de sauvegarde inconnu.");
        return cipher(Cipher.DECRYPT_MODE,password,Arrays.copyOfRange(raw,MAGIC.length,MAGIC.length+16),Arrays.copyOfRange(raw,MAGIC.length+16,start)).doFinal(raw,start,raw.length-start);
    }
}
