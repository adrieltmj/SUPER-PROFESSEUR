package org.superprofesseur.local;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Deliberately small offline arithmetic question grammar; not a language model. */
public final class LocalProfessor {
    private LocalProfessor(){}
    private static final String N="[+-]?\\d{1,16}(?:[.,]\\d{1,12})?";
    private static final Pattern ARITH=Pattern.compile("(?i)^(?:calcule\\s+)?("+N+")\\s*([+×*÷/−-])\\s*("+N+")\\s*\\??$");
    public static ScienceEngine.Result answer(String question){
        if(question==null||question.length()>300)throw new IllegalArgumentException("Question trop longue.");
        Matcher m=ARITH.matcher(question.trim());
        if(!m.matches())throw new IllegalArgumentException("Je traite pour le moment une opération entre deux nombres, par exemple « Calcule 12 × 3 ». Pour les autres calculs, utilise les instruments.");
        String op=m.group(2).replace('×','*').replace('÷','/').replace('−','-');
        return ScienceEngine.solve(0,new String[]{m.group(1),m.group(3),op});
    }
}
