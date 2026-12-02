package io.github.andrebismara.bajachallenge;

import android.app.Activity;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

/** Full-screen host for the game: a WebView that loads the bundled, offline page. */
public class MainActivity extends Activity {
    private WebView web;

    /** Settings that survive closing the game (volumes, stereo/mono, km/h or mph): the page calls
     *  BajaConfig.ler() at start and BajaConfig.gravar(json) on every change, nothing to save by hand. */
    private class Config {
        @JavascriptInterface
        public String ler() {
            return getSharedPreferences("baja", MODE_PRIVATE).getString("config", "");
        }

        @JavascriptInterface
        public void gravar(String json) {
            SharedPreferences.Editor e = getSharedPreferences("baja", MODE_PRIVATE).edit();
            e.putString("config", json);
            e.apply();
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.addJavascriptInterface(new Config(), "BajaConfig");
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        // the page reads its own bundled assets (models, textures, sounds) with XMLHttpRequest
        web.getSettings().setAllowFileAccess(true);
        web.getSettings().setAllowFileAccessFromFileURLs(true);
        web.getSettings().setAllowUniversalAccessFromFileURLs(true);
        web.setBackgroundColor(0xFF000000);
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
        web.requestFocus();
    }

    /** Hides the status and navigation bars (immersive mode). */
    @Override
    public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override
    protected void onPause() {
        web.evaluateJavascript("appPause()", null);
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        web.evaluateJavascript("window.appResume && appResume()", null);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        web.evaluateJavascript("appBack()", null);
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }
}
