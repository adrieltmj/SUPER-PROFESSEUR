package org.superprofesseur.local;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** Bounded Canvas view; no native GPU or general CAD claims. */
public final class LabPreview extends View{
    private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    private double[] samples,dimensions;
    private float angle=35;
    public LabPreview(Context c){super(c);setContentDescription("Aperçu scientifique");}
    public void curve(double[] values){samples=values.clone();dimensions=null;invalidate();}
    public void geometry(double[] values){dimensions=values.clone();samples=null;invalidate();}
    public void rotation(float a){angle=a;invalidate();}
    @Override protected void onDraw(Canvas c){
        super.onDraw(c);float w=getWidth(),h=getHeight();if(w<10||h<10)return;
        c.drawColor(0xff111b29);p.setColor(0xff8292a7);p.setStrokeWidth(2);p.setTextSize(14*getResources().getDisplayMetrics().scaledDensity);
        if(samples!=null){double lo=samples[0],hi=lo;for(double d:samples){lo=Math.min(lo,d);hi=Math.max(hi,d);}float x0=42,y0=h-28;
            c.drawLine(x0,15,x0,y0,p);c.drawLine(x0,y0,w-12,y0,p);p.setColor(0xffe4b967);float px=x0,py=0;
            for(int i=0;i<samples.length;i++){float x=x0+(w-x0-12)*i/(samples.length-1),y=hi==lo?h/2:y0-(float)((samples[i]-lo)/(hi-lo))*(h-55);if(i>0)c.drawLine(px,py,x,y,p);px=x;py=y;}return;}
        if(dimensions==null)return;
        double l=dimensions[0],b=dimensions[1],z=dimensions[2],max=Math.max(l,Math.max(b,z));
        float s=(float)(Math.min(w/4,h/3)/max);
        float[] xx={(float)l*s,(float)l*s,(float)b*s},yy={(float)z*s,(float)b*s,(float)z*s};
        p.setStyle(Paint.Style.STROKE);for(int i=0;i<3;i++){float x=12+w*i/3;c.drawRect(x,26,x+xx[i],26+yy[i],p);}p.setStyle(Paint.Style.FILL);for(int i=0;i<3;i++)c.drawText(new String[]{"Face","Dessus","Droite"}[i],12+w*i/3,20,p);
        double rad=Math.toRadians(angle),scale=Math.min(w*.65,h*.5)/Math.sqrt(l*l+b*b+z*z);
        float[][] pts=new float[8][2];for(int i=0;i<8;i++){double x=((i&1)==0?-l:l)/2,y=((i&2)==0?-b:b)/2,k=((i&4)==0?-z:z)/2;pts[i][0]=(float)(w/2+scale*(x*Math.cos(rad)-y*Math.sin(rad)));pts[i][1]=(float)(h*.70+scale*(.45*(x*Math.sin(rad)+y*Math.cos(rad))-.89*k));}
        p.setColor(0xffe4b967);for(int i=0;i<8;i++)for(int bit:new int[]{1,2,4})if((i&bit)==0)c.drawLine(pts[i][0],pts[i][1],pts[i|bit][0],pts[i|bit][1],p);
    }
}
