package io.github.rattenlord.chartraten;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.os.Bundle;
import android.view.View;
import android.view.Window;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.webkit.WebViewAssetLoader;

import com.google.android.play.core.appupdate.AppUpdateInfo;
import com.google.android.play.core.appupdate.AppUpdateManager;
import com.google.android.play.core.appupdate.AppUpdateManagerFactory;
import com.google.android.play.core.appupdate.AppUpdateOptions;
import com.google.android.play.core.install.model.AppUpdateType;
import com.google.android.play.core.install.model.UpdateAvailability;

public class MainActivity extends Activity {
    private WebView web;
    private AppUpdateManager aktualisierer;
    private static final int UPDATE_ANFRAGE = 4711;
    // "Spaeter" gedrueckt: dieselbe Version erst nach einem Tag wieder anbieten
    private static final long PAUSE_NACH_SPAETER_MS = 24L * 60 * 60 * 1000;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window fenster = getWindow();
        // Randlos (Edge-to-Edge): das Fenster zeichnet hinter die Systemleisten, der dunkle Hintergrund kommt vom Fenster
        WindowCompat.setDecorFitsSystemWindows(fenster, false);
        fenster.setBackgroundDrawable(new ColorDrawable(Color.parseColor("#0f1419")));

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
        // Inhalt nicht unter Systemleisten und Display-Ausschnitt schieben: die Insets werden als Padding gesetzt
        ViewCompat.setOnApplyWindowInsetsListener(web, (v, insets) -> {
            Insets rand = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            v.setPadding(rand.left, rand.top, rand.right, rand.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        // Dunkler Hintergrund: Symbole in Status- und Navigationsleiste hell
        WindowInsetsControllerCompat leisten = WindowCompat.getInsetsController(fenster, web);
        leisten.setAppearanceLightStatusBars(false);
        leisten.setAppearanceLightNavigationBars(false);

        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
        }
        aufNeueVersionPruefen();
    }

    // Fragt Google Play, ob eine neuere Version bereitsteht, und zeigt dann ein Popup
    private void aufNeueVersionPruefen() {
        try {
            aktualisierer = AppUpdateManagerFactory.create(this);
            aktualisierer.getAppUpdateInfo().addOnSuccessListener(info -> {
                if (info.updateAvailability() != UpdateAvailability.UPDATE_AVAILABLE) return;
                if (!info.isUpdateTypeAllowed(AppUpdateType.IMMEDIATE)) return;
                SharedPreferences ab = getSharedPreferences("update", MODE_PRIVATE);
                int version = info.availableVersionCode();
                long spaeter = ab.getLong("spaeter_" + version, 0);
                if (System.currentTimeMillis() - spaeter < PAUSE_NACH_SPAETER_MS) return;
                if (isFinishing()) return;
                new AlertDialog.Builder(this)
                        .setTitle("Neue Version verfügbar")
                        .setMessage("Eine neue Version von Chart Guesser ist im Play Store. Jetzt aktualisieren?")
                        .setPositiveButton("Aktualisieren", (d, w) -> updateStarten(info))
                        .setNegativeButton("Später", (d, w) -> ab.edit().putLong("spaeter_" + version, System.currentTimeMillis()).apply())
                        .show();
            });
        } catch (RuntimeException e) {
            // ohne Play Store (zum Beispiel Emulator ohne Google-Dienste): kein Hinweis
        }
    }

    private void updateStarten(AppUpdateInfo info) {
        try {
            aktualisierer.startUpdateFlowForResult(info, this,
                    AppUpdateOptions.newBuilder(AppUpdateType.IMMEDIATE).build(), UPDATE_ANFRAGE);
        } catch (Exception e) {
            // Play-Ablauf liess sich nicht starten: Store-Seite oeffnen
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + getPackageName())));
            } catch (ActivityNotFoundException e2) {
                // kein Store installiert
            }
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        // Ein begonnenes Update nach Rueckkehr in die App fortsetzen
        if (aktualisierer == null) return;
        aktualisierer.getAppUpdateInfo().addOnSuccessListener(info -> {
            if (info.updateAvailability() == UpdateAvailability.DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS) {
                updateStarten(info);
            }
        });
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