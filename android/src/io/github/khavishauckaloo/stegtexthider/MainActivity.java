package io.github.khavishauckaloo.stegtexthider;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.json.JSONException;
import org.json.JSONObject;

/** Shows the web UI's page and does its work on the phone. */
public class MainActivity extends Activity {
    private static final int OPEN = 1, SAVE = 2;
    private WebView web;
    private ValueCallback<Uri[]> chosen;
    private String toSave = "";

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(0xff131313);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        web.addJavascriptInterface(new Bridge(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (url.startsWith("https://")) startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (chosen != null) chosen.onReceiveValue(null);
                chosen = callback;
                startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT)
                        .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), OPEN);
                return true;
            }
        });
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
        if (request == OPEN && chosen != null) {
            chosen.onReceiveValue(uri == null ? null : new Uri[] {uri});
            chosen = null;
        } else if (request == SAVE && uri != null) {
            try (OutputStream out = getContentResolver().openOutputStream(uri)) {
                out.write(toSave.getBytes(StandardCharsets.UTF_8));
                say("enc-status", "ok", "File saved. Attach it to send it.");
            } catch (Exception e) {
                say("enc-status", "err", "The file could not be saved.");
            }
        }
    }

    private void say(String id, String kind, String text) {
        web.evaluateJavascript("setStatus(" + JSONObject.quote(id) + "," + JSONObject.quote(kind) + ","
                + JSONObject.quote(text) + ")", null);
    }

    /** What the page calls in place of the local server. Runs off the screen's thread. */
    private class Bridge {
        @JavascriptInterface
        public String call(String path, String body) {
            try {
                JSONObject in = new JSONObject(body), out = new JSONObject();
                try {
                    if (path.equals("/api/encode")) {
                        out.put("stego_text", Stego.encode(in.optString("cover"), in.optString("message"),
                                in.optString("password")));
                    } else if (path.equals("/api/decode")) {
                        out.put("message", Stego.decode(in.optString("stego_text"), in.optString("password")));
                    } else {
                        String text = in.optString("stego_text");
                        out.put("has_hidden_data", Stego.hasHiddenData(text));
                        out.put("invisible_count", Stego.invisibleCount(text));
                    }
                } catch (Stego.Problem e) {
                    out.put("error", e.getMessage());
                }
                return out.toString();
            } catch (JSONException e) {
                return "{\"error\":\"Request failed.\"}";
            }
        }

        @JavascriptInterface
        public void copy(String text) {
            ClipboardManager board = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            board.setPrimaryClip(ClipData.newPlainText("stegtexthider", text));
        }

        @JavascriptInterface
        public void save(String text) {
            toSave = text;
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain")
                    .putExtra(Intent.EXTRA_TITLE, "message.txt"), SAVE);
        }
    }
}
