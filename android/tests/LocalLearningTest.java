package org.superprofesseur.local;
import java.util.Random;
public final class LocalLearningTest {
    public static void main(String[] args){
        if(LocalLearning.recommend(new int[]{5,1,2})!=1)throw new AssertionError();
        if(!LocalLearning.correct("2/4","0.5")||LocalLearning.correct("1/0","1"))throw new AssertionError();
        Random r=new Random(42);
        for(int k=0;k<3;k++)for(int i=0;i<20;i++){
            String[] x=LocalLearning.exercise(k,r);
            if(x.length!=3||!LocalLearning.correct(x[1],x[1]))throw new AssertionError();
        }
        if(LocalLearning.TITLES.length!=7||LocalLearning.NOTES.length!=7)throw new AssertionError();
        System.out.println("Local learning checks passed");
    }
}
