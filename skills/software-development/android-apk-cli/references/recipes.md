# App recipes that need no library

Everything here uses platform APIs only (`android.*`), so there is no AAR resource
merging to worry about. Each snippet is verified against API 26-36.

## WebView shell (wrap a local HTML app / PWA)

`assets/www/index.html` + one activity:

```java
WebView wv = new WebView(this);
wv.getSettings().setJavaScriptEnabled(true);
wv.getSettings().setDomStorageEnabled(true);
wv.setWebViewClient(new WebViewClient());

// Serve assets over a virtual https origin so fetch/ServiceWorker/storage behave
wv.setWebViewClient(new WebViewClient() {
  @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
    String path = r.getUrl().getPath();                 // /index.html
    try {
      InputStream in = getAssets().open("www" + path);
      String mime = path.endsWith(".js") ? "application/javascript"
                  : path.endsWith(".css") ? "text/css" : "text/html";
      return new WebResourceResponse(mime, "utf-8", in);
    } catch (IOException e) { return null; }
  }
});
wv.loadUrl("https://appassets.androidplatform.net/index.html");
setContentView(wv);
```

`file://` URLs break `fetch()`, localStorage in some builds, and history
navigation; the virtual host fixes all three and needs no network permission.
Remember `android:usesCleartextTraffic` is irrelevant here (no network at all).

## SharedPreferences notes store (survives reinstall? no — survives updates)

```java
JSONArray arr = new JSONArray(raw);              // org.json is built in
sp.edit().putString("items", arr.toString()).apply();
```

Use `apply()` (async) for UI paths, `commit()` when the process may die next line.
For anything bigger than ~100 KB switch to SQLite:

```java
SQLiteDatabase db = openOrCreateDatabase("app.db", MODE_PRIVATE, null);
db.execSQL("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, body TEXT, created INTEGER)");
```

## Permissions

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />   <!-- API 33+ runtime -->
<uses-permission android:name="android.permission.READ_MEDIA_IMAGES" />    <!-- API 33+, replaces READ_EXTERNAL_STORAGE -->
```

Runtime request without AndroidX:

```java
if (Build.VERSION.SDK_INT >= 33) requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
```

Scoped storage: `getExternalFilesDir(null)` and `MediaStore` need no permission;
raw `/sdcard` paths do not work for apps targeting API 30+.

## Notifications

```java
NotificationChannel ch = new NotificationChannel("main", "یادآور", NotificationManager.IMPORTANCE_DEFAULT);
((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).createNotificationChannel(ch);
Notification n = new Notification.Builder(this, "main")
    .setSmallIcon(R.mipmap.ic_launcher).setContentTitle("…").setContentText("…").build();
```

## Opening another app / a URL

```java
startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com")));
startActivity(getPackageManager().getLaunchIntentForPackage("com.android.settings"));
```

## Persian fonts

`res/font/vazirmatn.ttf` (300 KB) then `android:fontFamily="@font/vazirmatn"` on the
root or per-TextView. Without a font the system falls back to Noto Naskh Arabic,
which is correct but wider — always test the longest string.

## Splash without a library

`themes.xml`: `<item name="android:windowBackground">@drawable/splash</item>`, then
in `onCreate` call `setTheme(R.style.AppTheme)` before `super.onCreate` when you
want the real theme. Keeps a 200 ms cold start from flashing white.

## Dark mode

`res/values-night/colors.xml` with the same names. `Theme.Material.DayNight`
(or `Theme.DeviceDefault.DayNight`) picks it up automatically.

## Widget QoL

Force RTL regardless of locale:

```xml
android:layoutDirection="rtl"   <!-- on each root layout -->
```

WebView with a Persian page: also set
`wv.getSettings().setTextZoom(100)` so the system font scale does not double-apply
with the page's own CSS.
