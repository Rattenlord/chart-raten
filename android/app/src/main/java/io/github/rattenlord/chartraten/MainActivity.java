package io.github.rattenlord.chartraten;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Color;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

public class MainActivity extends Activity {
    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window fenster = getWindow();
        fenster.setStatusBarColor(Color.parseColor("#0f1419"));
        fenster.setNavigationBarColor(Color.parseColor("#0f1419"));

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0f1419"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        // Die Seite kommt ueber https://appassets.androidplatform.net/assets/ statt file://: ES-Module (Firebase) und Anmeldung brauchen einen echten Ursprung
        final WebViewAssetLoader lader = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return lader.shouldInterceptRequest(request.getUrl());
            }

            // Fremde Links (GitHub, Google, mailto) im Browser bzw. Mailprogramm oeffnen, nicht in der Spielansicht
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri ziel = request.getUrl();
                if ("appassets.androidplatform.net".equals(ziel.getHost())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, ziel));
                } catch (ActivityNotFoundException e) {
                    // kein passendes Programm: Link bleibt ohne Wirkung
                }
                return true;
            }
        });
        setContentView(web);
        // Systemleisten nicht ueberlappen lassen (ab Android 15 sonst Edge-to-Edge)
        web.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });

        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}