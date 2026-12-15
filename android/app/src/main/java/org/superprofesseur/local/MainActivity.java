package org.superprofesseur.local;

import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebResourceError;
import android.webkit.WebSettings;
import android.webkit.CookieManager;
import android.widget.LinearLayout;
import android.widget.Button;
import android.widget.TextView;
import java.io.ByteArrayInputStream;

public final class MainActivity extends Activity {
    private static final String URL="http://127.0.0.1:8765/atelier";
    private WebView web;
    private TextView status;
    private boolean pageFailed;

    static boolean allowed(Uri uri) {
        return uri!=null && "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
            && uri.getPort()==8765 && uri.getUserInfo()==null;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setFitsSystemWindows(true);
        status=new TextView(this);
        status.setText("Prototype : moteur local de confiance requis sur 127.0.0.1:8765. Ne pas saisir de données sensibles.");
        root.addView(status);
        Button reload=new Button(this);
        reload.setText("Reconnecter le moteur local");
        root.addView(reload);
        web=new WebView(this);
        WebView.setWebContentsDebuggingEnabled(false);
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setDomStorageEnabled(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setSupportMultipleWindows(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setSaveFormData(false);
        CookieManager.getInstance().setAcceptCookie(false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){
                return !allowed(request.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest request){
                if(allowed(request.getUrl()))return null;
                return new WebResourceResponse("text/plain","UTF-8",403,"Forbidden",java.util.Collections.emptyMap(),
                    new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageStarted(WebView view,String url,android.graphics.Bitmap icon){pageFailed=false;}
            @Override public void onReceivedHttpError(WebView view,WebResourceRequest request,WebResourceResponse error){
                if(request.isForMainFrame()){pageFailed=true;status.setText("Erreur du moteur local.");}
            }
            @Override public void onReceivedError(WebView view,WebResourceRequest request,WebResourceError error){
                if(request.isForMainFrame()){pageFailed=true;status.setText("Moteur local indisponible. Démarrez le serveur puis reconnectez.");}
            }
            @Override public void onPageFinished(WebView view,String url){
                if(!pageFailed&&allowed(Uri.parse(url)))status.setText("Atelier local de test — serveur non authentifié. N’utilisez pas de données sensibles.");
            }
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1f));
        reload.setOnClickListener(v->web.loadUrl(URL));
        setContentView(root);
        web.loadUrl(URL);
    }
    @Override protected void onDestroy(){
        if(web!=null){web.stopLoading();web.destroy();}
        super.onDestroy();
    }
}
