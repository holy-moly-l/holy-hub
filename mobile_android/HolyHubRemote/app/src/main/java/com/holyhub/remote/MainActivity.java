package com.holyhub.remote;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.media.audiofx.Visualizer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.text.TextUtils;
import android.util.AttributeSet;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Spinner;
import android.widget.TextView;
import android.provider.OpenableColumns;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class MainActivity extends Activity {
    private static final String REMOTE_URL = "http://157.22.195.178:8788/";
    private static final String PREF_CONTROL_TOKEN = "relay_control_token";
    private static final String PREF_CURRENT_USER = "relay_current_user";
    private static final int REQUEST_RECORD_AUDIO = 44;
    private static final int REQUEST_NOTIFICATIONS = 45;
    private static final int REQUEST_PICK_AUDIO = 46;
    private static final long POLL_INTERVAL_MS = 90L;
    private static final long LOCAL_SYNC_INTERVAL_MS = 90L;
    private static final int MAX_UPLOAD_BYTES = 120 * 1024 * 1024;

    private final int bg = Color.rgb(17, 17, 17);
    private final int panel = Color.rgb(27, 27, 29);
    private final int panel2 = Color.rgb(34, 34, 36);
    private final int line = Color.rgb(60, 60, 64);
    private final int text = Color.rgb(242, 240, 237);
    private final int muted = Color.rgb(170, 166, 160);
    private final int dim = Color.rgb(120, 114, 108);
    private final int accent = Color.rgb(217, 100, 89);
    private final int accentHot = Color.rgb(237, 123, 112);
    private final int gold = Color.rgb(234, 216, 183);
    private final int green = Color.rgb(134, 163, 106);
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final StringBuilder fridayLog = new StringBuilder();
    private final ArrayList<JSONObject> tracks = new ArrayList<>();
    private final ArrayList<JSONObject> searchResults = new ArrayList<>();
    private final ArrayList<String> outputDevices = new ArrayList<>();
    private final ArrayList<TextView> syncStatusLabels = new ArrayList<>();
    private final LinkedHashMap<String, String> searchSourceLabels = new LinkedHashMap<>();

    private ScrollView authScroll;
    private FrameLayout contentHost;
    private LinearLayout musicPage;
    private LinearLayout profilePage;
    private LinearLayout settingsPage;
    private LinearLayout bottomNav;
    private FrameLayout musicSectionHost;
    private LinearLayout musicPlayerPage;
    private ScrollView musicLibraryPage;
    private ScrollView musicSearchPage;
    private TextView statusText;
    private TextView userNameText;
    private TextView trackTitleText;
    private TextView trackMetaText;
    private TextView timelineValueText;
    private TextView volumeValueText;
    private TextView profileUserValueText;
    private TextView profileTargetValueText;
    private TextView profileLibraryValueText;
    private TextView profileFavoriteValueText;
    private TextView settingsVoiceValueText;
    private TextView settingsServerValueText;
    private TextView settingsVersionValueText;
    private TextView settingsSessionValueText;
    private TextView targetHintText;
    private TextView syncStatusText;
    private EditText usernameInput;
    private EditText passwordInput;
    private EditText searchInput;
    private Spinner searchSourceSpinner;
    private Spinner outputSpinner;
    private Button loginButton;
    private Button registerButton;
    private Button refreshButton;
    private Button voiceButton;
    private Button logoutButton;
    private Button targetMobileButton;
    private Button targetPcButton;
    private Button favoriteFilterButton;
    private Button searchButton;
    private Button uploadButton;
    private Button prevButton;
    private Button playPauseButton;
    private Button nextButton;
    private Button musicNavButton;
    private Button profileNavButton;
    private Button settingsNavButton;
    private Button playerSectionButton;
    private Button librarySectionButton;
    private Button searchSectionButton;
    private SeekBar timelineSeek;
    private SeekBar volumeSeek;
    private LinearLayout outputRow;
    private LinearLayout searchResultsList;
    private LinearLayout libraryList;
    private MusicVisualizerView visualizerView;
    private AlertDialog fridayTerminalDialog;
    private TextView fridayTerminal;
    private ArrayAdapter<String> outputAdapter;
    private ArrayAdapter<String> searchSourceAdapter;

    private String authToken = "";
    private String controlToken = "";
    private String currentUsername = "";
    private String playbackTarget = "mobile";
    private String currentPage = "music";
    private String currentMusicSection = "player";
    private int currentIndex = -1;
    private boolean favoriteOnly;
    private boolean polling;
    private boolean syncingLocalState;
    private boolean isUpdatingOutputSpinner;
    private boolean ignoreTimelineCallback;
    private boolean ignoreVolumeCallback;
    private MediaPlayer mediaPlayer;
    private Visualizer audioVisualizer;
    private String lastRenderedLibraryKey = "";
    private String lastOutputKey = "";
    private String lastLocalSyncPayload = "";
    private int localTrackIndex = -1;
    private boolean localPreparing;
    private boolean localPlayRequested;
    private boolean pcOnline;
    private String previousPlaybackTarget = "mobile";
    private long lastVisualizerMoveSentAt;
    private long lastLengthMs;
    private float[] localVisualizerLevels = new float[64];
    private float[] remoteVisualizerLevels = new float[64];
    private float visualizerPulse = 0.04f;
    private final Runnable pollRunnable = new Runnable() {
        @Override
        public void run() {
            if (controlToken.isEmpty() || polling) {
                if (!controlToken.isEmpty()) {
                    handler.postDelayed(this, POLL_INTERVAL_MS);
                }
                return;
            }
            polling = true;
            new Thread(() -> {
                try {
                    JSONObject status = getJson("api/status?token=" + encodedControlToken());
                    handler.post(() -> applyStatus(status));
                } catch (Exception exc) {
                    handler.post(() -> statusText.setText("Сервер недоступен: " + exc.getMessage()));
                } finally {
                    polling = false;
                    if (!controlToken.isEmpty()) {
                        handler.postDelayed(pollRunnable, POLL_INTERVAL_MS);
                    }
                }
            }, "holyhub-poll").start();
        }
    };
    private final Runnable localSyncRunnable = new Runnable() {
        @Override
        public void run() {
            if ("mobile".equals(playbackTarget) && controlToken != null && !controlToken.isEmpty()) {
                syncLocalState(false);
            }
            handler.postDelayed(this, LOCAL_SYNC_INTERVAL_MS);
        }
    };
    private final BroadcastReceiver fridayLogReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (FridayVoiceService.ACTION_LOG.equals(intent.getAction())) {
                appendFridayLog(intent.getStringExtra(FridayVoiceService.EXTRA_LOG));
            }
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        System.setProperty("http.keepAlive", "false");
        Window window = getWindow();
        window.setStatusBarColor(bg);
        window.setNavigationBarColor(bg);
        seedSearchSources();
        buildUi();
        registerFridayLogReceiver();
        prepareFridayListener();
        if (!maybeHandleAutologinIntent(getIntent())) {
            restoreSession();
        }
        handler.post(localSyncRunnable);
    }

    private void seedSearchSources() {
        searchSourceLabels.put("archive_audio", "Архив аудио");
        searchSourceLabels.put("archive_live_music", "Live Music");
        searchSourceLabels.put("archive_netlabels", "Netlabels");
        searchSourceLabels.put("archive_video", "Архив видео");
    }

    private void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        root.setPadding(dp(10), dp(28), dp(10), dp(8));
        setContentView(root);

        root.addView(buildHeader(), new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        statusText = makeText("", muted, 12, false);
        statusText.setPadding(0, dp(6), 0, dp(4));
        root.addView(statusText, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        ));

        authScroll = new ScrollView(this);
        authScroll.setFillViewport(true);
        authScroll.addView(buildAuthCard(), new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT
        ));
        root.addView(authScroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f
        ));

        contentHost = new FrameLayout(this);
        contentHost.addView(buildContent(), new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        contentHost.setVisibility(View.GONE);
        root.addView(contentHost, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f
        ));
        bottomNav = buildBottomNav();
        bottomNav.setVisibility(View.GONE);
        LinearLayout.LayoutParams navParams = matchWidth();
        navParams.topMargin = dp(6);
        root.addView(bottomNav, navParams);

        appendFridayLog("Терминал запущен. Жду «Пятница, ...»");
    }

    private View buildHeader() {
        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);

        TextView title = makeText("Holy Hub", text, 20, true);
        title.setSingleLine(true);
        title.setEllipsize(TextUtils.TruncateAt.END);
        header.addView(title, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        refreshButton = makeButton("Обн.", accent, text, false);
        refreshButton.setOnClickListener(v -> refreshAll());
        header.addView(refreshButton);

        voiceButton = makeButton("", panel2, text, true);
        voiceButton.setOnClickListener(v -> toggleFridayVoice());
        updateFridayVoiceButton();
        updateSettingsSummary();
        LinearLayout.LayoutParams voiceParams = wrapParams();
        voiceParams.leftMargin = dp(8);
        header.addView(voiceButton, voiceParams);

        Button terminalButton = makeButton("Пятница", panel2, text, true);
        terminalButton.setOnClickListener(v -> showFridayTerminalDialog());
        LinearLayout.LayoutParams terminalParams = wrapParams();
        terminalParams.leftMargin = dp(8);
        header.addView(terminalButton, terminalParams);

        return header;
    }

    private View buildAuthCard() {
        LinearLayout card = panelCard();
        card.setPadding(dp(14), dp(14), dp(14), dp(14));

        card.addView(sectionTitle("Вход"), matchWidth());
        TextView hint = makeText("Войдите или зарегистрируйтесь. После этого приложение само подключится к VPS.", muted, 13, false);
        hint.setPadding(0, dp(4), 0, dp(10));
        card.addView(hint, matchWidth());

        usernameInput = makeInput("Логин", false);
        card.addView(usernameInput, matchWidth());

        passwordInput = makeInput("Пароль", true);
        LinearLayout.LayoutParams passwordParams = matchWidth();
        passwordParams.topMargin = dp(8);
        card.addView(passwordInput, passwordParams);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(10), 0, 0);
        loginButton = makeButton("Войти", accent, text, false);
        registerButton = makeButton("Регистрация", panel2, text, true);
        loginButton.setOnClickListener(v -> login(false));
        registerButton.setOnClickListener(v -> login(true));
        row.addView(loginButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams registerParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        registerParams.leftMargin = dp(8);
        row.addView(registerButton, registerParams);
        card.addView(row, matchWidth());

        return card;
    }

    private View buildContent() {
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT
        ));

        FrameLayout pageHost = new FrameLayout(this);
        musicPage = buildMusicPage();
        profilePage = buildProfilePage();
        settingsPage = buildSettingsPage();
        pageHost.addView(musicPage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        pageHost.addView(profilePage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        pageHost.addView(settingsPage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        body.addView(pageHost, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f
        ));
        showPage(currentPage);

        return body;
    }

    private LinearLayout buildMusicPage() {
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.addView(buildTargetPanel(), matchWidth());
        body.addView(buildMusicSectionTabs(), topMargin(matchWidth(), 6));

        musicSectionHost = new FrameLayout(this);
        musicPlayerPage = buildMusicPlayerPage();
        musicLibraryPage = new ScrollView(this);
        musicLibraryPage.setFillViewport(true);
        musicLibraryPage.setBackgroundColor(Color.TRANSPARENT);
        musicLibraryPage.addView(buildLibraryPanel(), new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT
        ));
        musicSearchPage = new ScrollView(this);
        musicSearchPage.setFillViewport(true);
        musicSearchPage.setBackgroundColor(Color.TRANSPARENT);
        musicSearchPage.addView(buildSearchPanel(), new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT
        ));
        musicSectionHost.addView(musicPlayerPage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        musicSectionHost.addView(musicLibraryPage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        musicSectionHost.addView(musicSearchPage, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        body.addView(musicSectionHost, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f
        ));
        showMusicSection(currentMusicSection);
        return body;
    }

    private LinearLayout buildMusicPlayerPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.addView(buildTrackPanel(), matchWidth());
        page.addView(buildVisualizerPanel(), topMargin(matchWidth(), 6));
        page.addView(buildTimelinePanel(), topMargin(matchWidth(), 6));
        page.addView(buildControlPanel(), topMargin(matchWidth(), 6));
        return page;
    }

    private View buildMusicSectionTabs() {
        LinearLayout tabs = panelCard();
        tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setPadding(dp(6), dp(6), dp(6), dp(6));

        playerSectionButton = makeButton("Сейчас", panel2, text, true);
        librarySectionButton = makeButton("Треки", panel2, text, true);
        searchSectionButton = makeButton("Добавить", panel2, text, true);
        playerSectionButton.setOnClickListener(v -> showMusicSection("player"));
        librarySectionButton.setOnClickListener(v -> showMusicSection("library"));
        searchSectionButton.setOnClickListener(v -> showMusicSection("search"));

        tabs.addView(playerSectionButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams libraryParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        libraryParams.leftMargin = dp(6);
        tabs.addView(librarySectionButton, libraryParams);
        LinearLayout.LayoutParams searchParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        searchParams.leftMargin = dp(6);
        tabs.addView(searchSectionButton, searchParams);
        return tabs;
    }

    private LinearLayout buildProfilePage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);

        LinearLayout hero = panelCard();
        hero.setPadding(dp(14), dp(14), dp(14), dp(14));
        hero.addView(sectionTitle("Профиль"), matchWidth());
        TextView heroHint = makeText("Твой аккаунт, библиотека и быстрые действия собраны здесь.", muted, 13, false);
        heroHint.setPadding(0, dp(6), 0, 0);
        hero.addView(heroHint, matchWidth());
        page.addView(hero, matchWidth());

        LinearLayout account = panelCard();
        account.setPadding(dp(14), dp(14), dp(14), dp(14));
        account.addView(sectionTitle("Аккаунт"), matchWidth());
        profileUserValueText = makeText("-", gold, 16, true);
        userNameText = profileUserValueText;
        profileUserValueText.setPadding(0, dp(8), 0, 0);
        account.addView(profileUserValueText, matchWidth());
        addMetaLine(account, "Где сейчас играет музыка", true);
        profileTargetValueText = makeText("Телефон", text, 13, true);
        account.addView(profileTargetValueText, matchWidth());
        page.addView(account, topMargin(matchWidth(), 8));

        LinearLayout library = panelCard();
        library.setPadding(dp(14), dp(14), dp(14), dp(14));
        library.addView(sectionTitle("Библиотека"), matchWidth());
        profileLibraryValueText = makeText("Треков: 0", text, 13, true);
        profileLibraryValueText.setPadding(0, dp(8), 0, 0);
        library.addView(profileLibraryValueText, matchWidth());
        profileFavoriteValueText = makeText("Любимых: 0", muted, 13, false);
        profileFavoriteValueText.setPadding(0, dp(4), 0, 0);
        library.addView(profileFavoriteValueText, matchWidth());
        page.addView(library, topMargin(matchWidth(), 8));

        page.addView(buildSyncPanel(false), topMargin(matchWidth(), 8));

        LinearLayout actions = panelCard();
        actions.setPadding(dp(14), dp(14), dp(14), dp(14));
        actions.addView(sectionTitle("Действия"), matchWidth());
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(10), 0, 0);
        Button terminalButton = makeButton("Пятница", panel2, text, true);
        terminalButton.setOnClickListener(v -> showFridayTerminalDialog());
        row.addView(terminalButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        logoutButton = makeButton("Выйти", accent, text, false);
        logoutButton.setOnClickListener(v -> logout());
        LinearLayout.LayoutParams logoutParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        logoutParams.leftMargin = dp(8);
        row.addView(logoutButton, logoutParams);
        actions.addView(row, matchWidth());
        page.addView(actions, topMargin(matchWidth(), 8));

        return page;
    }

    private View buildSyncPanel(boolean compact) {
        LinearLayout sync = panelCard();
        sync.setPadding(dp(12), dp(10), dp(12), dp(10));
        sync.addView(sectionTitle(compact ? "Синхронизация" : "Синхронизация музыки"), matchWidth());
        TextView syncHint = makeText(
                compact
                        ? "Треки с ПК добавляются на сервер автоматически."
                        : "ПК сам отправляет новые треки на сервер. Кнопки ниже нужны для ручной проверки.",
                muted,
                compact ? 12 : 13,
                false
        );
        syncHint.setPadding(0, dp(4), 0, 0);
        sync.addView(syncHint, matchWidth());
        LinearLayout syncRow = new LinearLayout(this);
        syncRow.setOrientation(LinearLayout.HORIZONTAL);
        syncRow.setPadding(0, dp(8), 0, 0);
        Button importFromPcButton = makeButton("С ПК на сервер", accent, text, false);
        importFromPcButton.setOnClickListener(v -> requestLibrarySync("pc_to_server"));
        syncRow.addView(importFromPcButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        Button importToPcButton = makeButton("С сервера на ПК", panel2, text, true);
        importToPcButton.setOnClickListener(v -> requestLibrarySync("server_to_pc"));
        LinearLayout.LayoutParams syncButtonParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        syncButtonParams.leftMargin = dp(6);
        syncRow.addView(importToPcButton, syncButtonParams);
        sync.addView(syncRow, matchWidth());
        TextView status = makeText("Автоимпорт включен.", muted, 12, false);
        status.setPadding(0, dp(6), 0, 0);
        sync.addView(status, matchWidth());
        syncStatusText = status;
        syncStatusLabels.add(status);
        return sync;
    }

    private LinearLayout buildSettingsPage() {
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);

        LinearLayout hero = panelCard();
        hero.setPadding(dp(14), dp(14), dp(14), dp(14));
        hero.addView(sectionTitle("Настройки"), matchWidth());
        TextView heroHint = makeText("Голос Пятницы, подключение и состояние приложения.", muted, 13, false);
        heroHint.setPadding(0, dp(6), 0, 0);
        hero.addView(heroHint, matchWidth());
        page.addView(hero, matchWidth());

        LinearLayout controls = panelCard();
        controls.setPadding(dp(14), dp(14), dp(14), dp(14));
        controls.addView(sectionTitle("Быстрые действия"), matchWidth());
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(10), 0, 0);
        Button refreshDataButton = makeButton("Обновить", accent, text, false);
        refreshDataButton.setOnClickListener(v -> refreshAll());
        row.addView(refreshDataButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        Button pairButton = makeButton("Переподключить", panel2, text, true);
        pairButton.setOnClickListener(v -> pairControlToken());
        LinearLayout.LayoutParams pairParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        pairParams.leftMargin = dp(8);
        row.addView(pairButton, pairParams);
        controls.addView(row, matchWidth());

        voiceButton = makeButton("", panel2, text, true);
        voiceButton.setOnClickListener(v -> toggleFridayVoice());
        updateFridayVoiceButton();
        LinearLayout.LayoutParams voiceParams = matchWidth();
        voiceParams.topMargin = dp(8);
        controls.addView(voiceButton, voiceParams);
        page.addView(controls, topMargin(matchWidth(), 8));

        LinearLayout info = panelCard();
        info.setPadding(dp(14), dp(14), dp(14), dp(14));
        info.addView(sectionTitle("Состояние"), matchWidth());
        addMetaLine(info, "Голос Пятницы", true);
        settingsVoiceValueText = makeText("Включен", text, 13, true);
        info.addView(settingsVoiceValueText, matchWidth());
        addMetaLine(info, "Сервер", true);
        settingsServerValueText = makeText("-", text, 13, true);
        info.addView(settingsServerValueText, matchWidth());
        addMetaLine(info, "Версия приложения", true);
        settingsVersionValueText = makeText("-", text, 13, true);
        info.addView(settingsVersionValueText, matchWidth());
        addMetaLine(info, "Сессия", true);
        settingsSessionValueText = makeText("-", text, 13, true);
        info.addView(settingsSessionValueText, matchWidth());
        page.addView(info, topMargin(matchWidth(), 8));

        return page;
    }

    private LinearLayout buildBottomNav() {
        LinearLayout nav = panelCard();
        nav.setOrientation(LinearLayout.HORIZONTAL);
        nav.setPadding(dp(6), dp(6), dp(6), dp(6));

        musicNavButton = makeButton("Музыка", panel2, text, true);
        profileNavButton = makeButton("Профиль", panel2, text, true);
        settingsNavButton = makeButton("Настройки", panel2, text, true);

        musicNavButton.setOnClickListener(v -> showPage("music"));
        profileNavButton.setOnClickListener(v -> showPage("profile"));
        settingsNavButton.setOnClickListener(v -> showPage("settings"));

        nav.addView(musicNavButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams profileParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        profileParams.leftMargin = dp(8);
        nav.addView(profileNavButton, profileParams);
        LinearLayout.LayoutParams settingsParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        settingsParams.leftMargin = dp(8);
        nav.addView(settingsNavButton, settingsParams);

        return nav;
    }

    private View buildUserBar() {
        LinearLayout row = panelCard();
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(12), dp(10), dp(12), dp(10));

        userNameText = makeText("", gold, 14, true);
        row.addView(userNameText, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        logoutButton = makeButton("Выйти", panel2, text, true);
        logoutButton.setOnClickListener(v -> logout());
        row.addView(logoutButton);
        return row;
    }

    private View buildTargetPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(8), dp(6), dp(8), dp(6));

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        top.setGravity(Gravity.CENTER_VERTICAL);
        TextView label = makeText("Где играет", muted, 12, true);
        top.addView(label, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 0.9f));

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);

        targetMobileButton = makeButton("Телефон", accent, text, false);
        targetPcButton = makeButton("Компьютер", panel2, text, true);
        targetMobileButton.setOnClickListener(v -> setPlaybackTarget("mobile"));
        targetPcButton.setOnClickListener(v -> setPlaybackTarget("pc"));
        row.addView(targetMobileButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams pcParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        pcParams.leftMargin = dp(6);
        row.addView(targetPcButton, pcParams);
        top.addView(row, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 2.4f));
        panelView.addView(top, matchWidth());

        targetHintText = makeText("Телефон играет музыку из серверной библиотеки.", muted, 12, false);
        targetHintText.setPadding(0, dp(4), 0, 0);
        panelView.addView(targetHintText, matchWidth());
        return panelView;
    }

    private View buildTrackPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(10), dp(10), dp(10), dp(10));
        trackTitleText = makeText("Выберите трек", text, 19, true);
        trackTitleText.setSingleLine(true);
        trackTitleText.setEllipsize(TextUtils.TruncateAt.END);
        trackMetaText = makeText("0:00 / 0:00 · Готово", muted, 13, false);
        trackMetaText.setPadding(0, dp(6), 0, 0);
        panelView.addView(trackTitleText, matchWidth());
        panelView.addView(trackMetaText, matchWidth());
        return panelView;
    }

    private View buildVisualizerPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(6), dp(6), dp(6), dp(6));
        visualizerView = new MusicVisualizerView(this);
        visualizerView.setBackground(rounded(panel2, line, 8));
        visualizerView.setMinimumHeight(dp(96));
        visualizerView.setTouchCallback((action, x, y) -> sendVisualizer(action, x, y));
        panelView.addView(visualizerView, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                dp(96)
        ));
        return panelView;
    }

    private View buildTimelinePanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(12), dp(12), dp(12), dp(12));
        panelView.addView(sectionTitle("Позиция"), matchWidth());

        timelineSeek = new SeekBar(this);
        timelineSeek.setMax(1000);
        timelineSeek.setPadding(0, dp(6), 0, 0);
        timelineSeek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
                if (fromUser) {
                    timelineValueText.setText(progressToTime(progress));
                }
            }

            @Override
            public void onStartTrackingTouch(SeekBar seekBar) {
                ignoreTimelineCallback = true;
            }

            @Override
            public void onStopTrackingTouch(SeekBar seekBar) {
                ignoreTimelineCallback = false;
                seekToProgress(seekBar.getProgress());
            }
        });
        panelView.addView(timelineSeek, matchWidth());

        timelineValueText = makeText("0:00", gold, 12, true);
        timelineValueText.setGravity(Gravity.END);
        panelView.addView(timelineValueText, matchWidth());
        return panelView;
    }

    private View buildControlPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(12), dp(12), dp(12), dp(12));

        LinearLayout controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.HORIZONTAL);
        prevButton = makeButton("Назад", panel2, text, true);
        playPauseButton = makeButton("Играть", accent, text, false);
        nextButton = makeButton("Дальше", panel2, text, true);
        prevButton.setOnClickListener(v -> control("previous"));
        playPauseButton.setOnClickListener(v -> control("toggle"));
        nextButton.setOnClickListener(v -> control("next"));
        controls.addView(prevButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams playParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        playParams.leftMargin = dp(6);
        controls.addView(playPauseButton, playParams);
        LinearLayout.LayoutParams nextParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        nextParams.leftMargin = dp(6);
        controls.addView(nextButton, nextParams);
        panelView.addView(controls, matchWidth());

        LinearLayout volumeRow = new LinearLayout(this);
        volumeRow.setOrientation(LinearLayout.HORIZONTAL);
        volumeRow.setGravity(Gravity.CENTER_VERTICAL);
        volumeRow.setPadding(0, dp(6), 0, 0);
        TextView volumeLabel = makeText("Громкость", muted, 12, true);
        volumeRow.addView(volumeLabel, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        volumeSeek = new SeekBar(this);
        volumeSeek.setMax(100);
        volumeSeek.setProgress(75);
        volumeSeek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
                volumeValueText.setText(progress + "%");
                if (fromUser && !ignoreVolumeCallback) {
                    setVolume(progress);
                }
            }

            @Override
            public void onStartTrackingTouch(SeekBar seekBar) {
                ignoreVolumeCallback = false;
            }

            @Override
            public void onStopTrackingTouch(SeekBar seekBar) {
            }
        });
        volumeRow.addView(volumeSeek, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        volumeValueText = makeText("75%", gold, 12, true);
        volumeValueText.setGravity(Gravity.END);
        volumeRow.addView(volumeValueText, new LinearLayout.LayoutParams(dp(44), LinearLayout.LayoutParams.WRAP_CONTENT));
        panelView.addView(volumeRow, matchWidth());

        outputRow = new LinearLayout(this);
        outputRow.setOrientation(LinearLayout.HORIZONTAL);
        outputRow.setGravity(Gravity.CENTER_VERTICAL);
        outputRow.setPadding(0, dp(6), 0, 0);
        TextView outputLabel = makeText("Вывод", muted, 12, true);
        outputRow.addView(outputLabel, new LinearLayout.LayoutParams(dp(70), LinearLayout.LayoutParams.WRAP_CONTENT));

        outputSpinner = new Spinner(this);
        outputAdapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, outputDevices);
        outputAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        outputSpinner.setAdapter(outputAdapter);
        outputSpinner.setPopupBackgroundDrawable(rounded(panel2, line, 8));
        outputSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                if (isUpdatingOutputSpinner || position < 0 || position >= outputDevices.size()) {
                    return;
                }
                if ("pc".equals(playbackTarget)) {
                    setOutputDevice(outputDevices.get(position));
                }
            }

            @Override
            public void onNothingSelected(AdapterView<?> parent) {
            }
        });
        outputRow.addView(outputSpinner, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        panelView.addView(outputRow, matchWidth());

        return panelView;
    }

    private View buildSearchPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(12), dp(12), dp(12), dp(12));
        panelView.addView(sectionTitle("Добавить музыку"), matchWidth());
        TextView hint = makeText("Найди трек онлайн или загрузи аудиофайл с телефона.", muted, 12, false);
        hint.setPadding(0, dp(4), 0, 0);
        panelView.addView(hint, matchWidth());

        searchSourceSpinner = new Spinner(this);
        searchSourceAdapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, new ArrayList<>(searchSourceLabels.values()));
        searchSourceAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        searchSourceSpinner.setAdapter(searchSourceAdapter);
        searchSourceSpinner.setPopupBackgroundDrawable(rounded(panel2, line, 8));
        LinearLayout.LayoutParams spinnerParams = matchWidth();
        spinnerParams.topMargin = dp(8);
        panelView.addView(searchSourceSpinner, spinnerParams);

        searchInput = makeInput("Название песни или артист", false);
        LinearLayout.LayoutParams inputParams = matchWidth();
        inputParams.topMargin = dp(8);
        panelView.addView(searchInput, inputParams);

        LinearLayout buttonsRow = new LinearLayout(this);
        buttonsRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rowParams = matchWidth();
        rowParams.topMargin = dp(8);
        panelView.addView(buttonsRow, rowParams);

        searchButton = makeButton("Найти онлайн", accent, text, false);
        searchButton.setOnClickListener(v -> searchOnServer());
        buttonsRow.addView(searchButton, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        uploadButton = makeButton("Файл с телефона", panel2, text, true);
        uploadButton.setOnClickListener(v -> pickAudioFile());
        LinearLayout.LayoutParams uploadParams = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        uploadParams.leftMargin = dp(8);
        buttonsRow.addView(uploadButton, uploadParams);

        searchResultsList = new LinearLayout(this);
        searchResultsList.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams resultsParams = matchWidth();
        resultsParams.topMargin = dp(10);
        panelView.addView(searchResultsList, resultsParams);
        return panelView;
    }

    private View buildLibraryPanel() {
        LinearLayout panelView = panelCard();
        panelView.setOrientation(LinearLayout.VERTICAL);
        panelView.setPadding(dp(12), dp(12), dp(12), dp(12));

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);

        TextView title = sectionTitle("Библиотека");
        header.addView(title, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        favoriteFilterButton = makeButton("Все", panel2, text, true);
        favoriteFilterButton.setOnClickListener(v -> {
            favoriteOnly = !favoriteOnly;
            renderLibrary();
        });
        header.addView(favoriteFilterButton);
        panelView.addView(header, matchWidth());

        panelView.addView(buildSyncPanel(true), topMargin(matchWidth(), 8));

        libraryList = new LinearLayout(this);
        libraryList.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams listParams = matchWidth();
        listParams.topMargin = dp(10);
        panelView.addView(libraryList, listParams);
        return panelView;
    }

    private void restoreSession() {
        SharedPreferences prefs = prefs();
        authToken = prefs.getString(FridayVoiceService.PREF_AUTH_TOKEN, "");
        controlToken = prefs.getString(PREF_CONTROL_TOKEN, "");
        currentUsername = prefs.getString(PREF_CURRENT_USER, "");
        if (authToken == null) authToken = "";
        if (controlToken == null) controlToken = "";
        if (currentUsername == null) currentUsername = "";
        if (authToken.isEmpty()) {
            showAuthState("Войдите в аккаунт.");
            return;
        }
        loadCurrentUser(true);
    }

    private boolean maybeHandleAutologinIntent(Intent intent) {
        if (intent == null) {
            return false;
        }
        String username = intent.getStringExtra("autologin_user");
        String password = intent.getStringExtra("autologin_password");
        boolean requested = intent.getBooleanExtra("autologin", false);
        if (!requested || TextUtils.isEmpty(username) || TextUtils.isEmpty(password)) {
            return false;
        }
        clearSession();
        if (usernameInput != null) {
            usernameInput.setText(username);
        }
        if (passwordInput != null) {
            passwordInput.setText(password);
        }
        statusText.setText("Вхожу в аккаунт...");
        login(false);
        return true;
    }

    private void prepareFridayListener() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQUEST_NOTIFICATIONS);
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            appendFridayLog("Нужно разрешение микрофона.");
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQUEST_RECORD_AUDIO);
            return;
        }
        startFridayVoiceService();
    }

    private void startFridayVoiceService() {
        Intent serviceIntent = new Intent(this, FridayVoiceService.class);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(serviceIntent);
        } else {
            startService(serviceIntent);
        }
        appendFridayLog("Фоновая Пятница запущена.");
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQUEST_RECORD_AUDIO
                && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            appendFridayLog("Микрофон разрешён.");
            startFridayVoiceService();
        } else if (requestCode == REQUEST_RECORD_AUDIO) {
            appendFridayLog("Микрофон не разрешён. Пятница в фоне не услышит команды.");
        }
    }

    private void registerFridayLogReceiver() {
        IntentFilter filter = new IntentFilter(FridayVoiceService.ACTION_LOG);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(fridayLogReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            registerReceiver(fridayLogReceiver, filter);
        }
    }

    private void login(boolean register) {
        final String username = textOf(usernameInput);
        final String password = textOf(passwordInput);
        if (username.length() < 3) {
            statusText.setText("Логин должен быть не короче 3 символов.");
            return;
        }
        if (password.length() < 4) {
            statusText.setText("Пароль должен быть не короче 4 символов.");
            return;
        }
        setAuthBusy(true, register ? "Создаю аккаунт..." : "Вхожу...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("username", username);
                payload.put("password", password);
                JSONObject response = postJson(register ? "api/register" : "api/login", payload, false);
                authToken = response.optString("auth_token", "");
                currentUsername = response.optJSONObject("user") != null
                        ? response.optJSONObject("user").optString("username", username)
                        : username;
                saveAuthToken(authToken);
                prefs().edit().putString(PREF_CURRENT_USER, currentUsername).apply();
                handler.post(() -> {
                    statusText.setText(register ? "Аккаунт создан." : "Вход выполнен.");
                    loadCurrentUser(true);
                });
            } catch (Exception exc) {
                handler.post(() -> {
                    statusText.setText("Не вышло: " + exc.getMessage());
                    setAuthBusy(false, null);
                });
            }
        }, register ? "holyhub-register" : "holyhub-login").start();
    }

    private void loadCurrentUser(boolean autoPair) {
        statusText.setText("Проверяю сессию...");
        new Thread(() -> {
            try {
                JSONObject data = getJson("api/me");
                currentUsername = data.optJSONObject("user") != null
                        ? data.optJSONObject("user").optString("username", currentUsername)
                        : currentUsername;
                prefs().edit().putString(PREF_CURRENT_USER, currentUsername).apply();
                handler.post(() -> {
                    showContentState();
                    if (autoPair) {
                        pairControlToken();
                    }
                });
            } catch (Exception exc) {
                handler.post(() -> {
                    clearSession();
                    showAuthState("Сессия истекла. Войдите ещё раз.");
                });
            }
        }, "holyhub-me").start();
    }

    private void pairControlToken() {
        statusText.setText("Подключаю пульт...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("code", "online");
                JSONObject response = postJson("api/pair", payload, true);
                controlToken = response.optString("token", "");
                prefs().edit().putString(PREF_CONTROL_TOKEN, controlToken).apply();
                handler.post(() -> {
                    statusText.setText("Пульт подключён.");
                    refreshAll();
                    restartPolling();
                });
            } catch (Exception exc) {
                handler.post(() -> statusText.setText("Не смог подключить пульт: " + exc.getMessage()));
            }
        }, "holyhub-pair").start();
    }

    private void refreshAll() {
        if (authToken.isEmpty()) {
            showAuthState("Войдите в аккаунт.");
            return;
        }
        if (controlToken.isEmpty()) {
            pairControlToken();
            return;
        }
        loadLibrary();
        restartPolling();
        statusText.setText("Обновляю состояние...");
    }

    private void restartPolling() {
        handler.removeCallbacks(pollRunnable);
        if (!controlToken.isEmpty()) {
            handler.post(pollRunnable);
        }
    }

    private void loadLibrary() {
        if (controlToken.isEmpty()) {
            return;
        }
        new Thread(() -> {
            try {
                JSONObject data = getJson("api/library?token=" + encodedControlToken());
                JSONArray array = data.optJSONArray("tracks");
                handler.post(() -> {
                    replaceJsonList(tracks, array);
                    renderLibrary();
                });
            } catch (Exception exc) {
                handler.post(() -> statusText.setText("Не смог загрузить библиотеку: " + exc.getMessage()));
            }
        }, "holyhub-library").start();
    }

    private void searchOnServer() {
        if (!"mobile".equals(playbackTarget)) {
            statusText.setText("Поиск доступен в режиме Мобилка.");
            return;
        }
        final String query = textOf(searchInput);
        if (query.isEmpty()) {
            statusText.setText("Введите запрос.");
            return;
        }
        final String source = searchSourceKey();
        searchButton.setEnabled(false);
        searchButton.setText("Ищу...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put("query", query);
                payload.put("source", source);
                JSONObject data = postJson("api/search", payload, true);
                JSONArray array = data.optJSONArray("results");
                handler.post(() -> {
                    replaceJsonList(searchResults, array);
                    renderSearchResults();
                    searchButton.setEnabled(true);
                    searchButton.setText("Найти");
                    statusText.setText(searchResults.isEmpty() ? "Ничего не нашлось." : "Готово. Можно скачивать.");
                });
            } catch (Exception exc) {
                handler.post(() -> {
                    searchButton.setEnabled(true);
                    searchButton.setText("Найти");
                    statusText.setText("Поиск не удался: " + exc.getMessage());
                });
            }
        }, "holyhub-search").start();
    }

    private void downloadSearchResult(int index) {
        if (index < 0) {
            return;
        }
        statusText.setText("Скачиваю на сервер...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put("result_index", index);
                postJson("api/download", payload, true);
                handler.post(() -> {
                    statusText.setText("Скачано в вашу библиотеку.");
                    loadLibrary();
                });
            } catch (Exception exc) {
                handler.post(() -> statusText.setText("Не удалось скачать: " + exc.getMessage()));
            }
        }, "holyhub-download").start();
    }

    private void pickAudioFile() {
        if (!"mobile".equals(playbackTarget)) {
            statusText.setText("Загрузка файла доступна в режиме Мобилка.");
            return;
        }
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("audio/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{
                "audio/*",
                "audio/mpeg",
                "audio/mp4",
                "audio/x-wav",
                "audio/flac",
                "audio/ogg"
        });
        startActivityForResult(intent, REQUEST_PICK_AUDIO);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_PICK_AUDIO && resultCode == RESULT_OK && data != null && data.getData() != null) {
            uploadSelectedFile(data.getData());
        }
    }

    private void uploadSelectedFile(Uri uri) {
        final String displayName = resolveDisplayName(uri);
        statusText.setText("Загружаю файл на сервер...");
        new Thread(() -> {
            try {
                byte[] bytes = readUriBytes(uri);
                if (bytes.length == 0) {
                    throw new RuntimeException("Файл пустой.");
                }
                if (bytes.length > MAX_UPLOAD_BYTES) {
                    throw new RuntimeException("Файл слишком большой для загрузки.");
                }
                String contentType = getContentResolver().getType(uri);
                JSONObject response = postBinary(
                        "api/upload?token=" + encodedControlToken() + "&name=" + urlEncode(displayName),
                        bytes,
                        TextUtils.isEmpty(contentType) ? "application/octet-stream" : contentType
                );
                handler.post(() -> {
                    statusText.setText("Файл добавлен в библиотеку.");
                    loadLibrary();
                    JSONObject track = response.optJSONObject("track");
                    if (track != null) {
                        searchInput.setText(track.optString("title", ""));
                    }
                });
            } catch (Exception exc) {
                handler.post(() -> statusText.setText("Не удалось загрузить файл: " + exc.getMessage()));
            }
        }, "holyhub-upload").start();
    }

    private void setPlaybackTarget(String target) {
        if (controlToken.isEmpty()) {
            return;
        }
        statusText.setText("Переключаю режим...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put("target", target);
                JSONObject response = postJson("api/target", payload, true);
                final String resolved = response.optString("target", target);
                handler.post(() -> {
                    playbackTarget = "pc".equals(resolved) ? "pc" : "mobile";
                    if ("pc".equals(playbackTarget)) {
                        releasePlayer();
                    }
                    updateTargetButtons();
                    statusText.setText("pc".equals(playbackTarget) ? "Режим ПК." : "Режим Мобилка.");
                    loadLibrary();
                    restartPolling();
                });
            } catch (Exception exc) {
                handler.post(() -> statusText.setText("Не смог переключить режим: " + exc.getMessage()));
            }
        }, "holyhub-target").start();
    }

    private void control(String action) {
        if (controlToken.isEmpty()) {
            return;
        }
        if ("mobile".equals(playbackTarget)) {
            if ("toggle".equals(action)) {
                if (mediaPlayer != null && !localPreparing && localTrackIndex >= 0) {
                    if (mediaPlayer.isPlaying()) {
                        mediaPlayer.pause();
                    } else {
                        mediaPlayer.start();
                    }
                    syncLocalState(true);
                } else if (currentIndex >= 0) {
                    playTrack(currentIndex);
                } else if (!tracks.isEmpty()) {
                    playTrack(0);
                }
                return;
            }
            if ("next".equals(action) || "previous".equals(action)) {
                if (tracks.isEmpty()) {
                    return;
                }
                int base = currentIndex >= 0 ? currentIndex : 0;
                int nextIndex = "previous".equals(action)
                        ? (base - 1 + tracks.size()) % tracks.size()
                        : (base + 1) % tracks.size();
                sendSimpleCommand("api/control", "action", action);
                playTrack(nextIndex);
                return;
            }
        }
        sendSimpleCommand("api/control", "action", action);
    }

    private void playTrack(int index) {
        if (index < 0) {
            return;
        }
        sendSimpleCommand("api/play", "index", index);
        if ("mobile".equals(playbackTarget)) {
            startMobilePlayback(index, true);
        }
    }

    private void setVolume(int volume) {
        final int clamped = Math.max(0, Math.min(100, volume));
        if ("mobile".equals(playbackTarget) && mediaPlayer != null) {
            float value = clamped / 100f;
            mediaPlayer.setVolume(value, value);
            syncLocalState(false);
        }
        sendSimpleCommand("api/volume", "volume", clamped);
    }

    private void seekToProgress(int progress) {
        final int positionMs;
        if (timelineSeek.getMax() <= 0) {
            positionMs = 0;
        } else {
            long lengthMs = lastLengthMs;
            positionMs = lengthMs <= 0 ? 0 : (int) Math.max(0, Math.min(lengthMs, (lengthMs * progress) / timelineSeek.getMax()));
        }
        if ("mobile".equals(playbackTarget) && mediaPlayer != null && !localPreparing) {
            try {
                mediaPlayer.seekTo(positionMs);
                syncLocalState(true);
            } catch (Exception ignored) {
            }
        }
        sendSimpleCommand("api/seek", "position_ms", positionMs);
    }

    private void setOutputDevice(String label) {
        if (!"pc".equals(playbackTarget) || label == null || label.isEmpty()) {
            return;
        }
        sendSimpleCommand("api/output", "device", label);
    }

    private void toggleFavorite(int index) {
        if (index < 0) {
            return;
        }
        sendSimpleCommand("api/favorite", "index", index);
        handler.postDelayed(this::loadLibrary, 220);
    }

    private void sendVisualizer(String action, float xRatio, float yRatio) {
        if (controlToken.isEmpty()) {
            return;
        }
        long now = System.currentTimeMillis();
        if ("move".equals(action) && now - lastVisualizerMoveSentAt < 45L) {
            return;
        }
        if ("move".equals(action)) {
            lastVisualizerMoveSentAt = now;
        }
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put("action", action);
                payload.put("x", xRatio);
                payload.put("y", yRatio);
                postJson("api/visualizer", payload, true);
            } catch (Exception ignored) {
            }
        }, "holyhub-viz").start();
    }

    private void sendSimpleCommand(String path, String key, Object value) {
        if (controlToken.isEmpty()) {
            return;
        }
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put(key, value);
                postJson(path, payload, true);
            } catch (Exception ignored) {
            }
        }, "holyhub-cmd").start();
    }

    private void applyStatus(JSONObject status) {
        String oldPlaybackTarget = playbackTarget;
        playbackTarget = "pc".equals(status.optString("playback_target", playbackTarget)) ? "pc" : "mobile";
        boolean targetChanged = !playbackTarget.equals(oldPlaybackTarget) || !playbackTarget.equals(previousPlaybackTarget);
        previousPlaybackTarget = playbackTarget;
        pcOnline = status.optBoolean("pc_online", pcOnline);
        currentIndex = status.optInt("current_index", -1);
        trackTitleText.setText(nonEmpty(status.optString("title", ""), "Выберите трек"));
        String meta = nonEmpty(status.optString("position_text", "0:00"), "0:00")
                + " / "
                + nonEmpty(status.optString("length_text", "0:00"), "0:00")
                + " · "
                + nonEmpty(status.optString("state", "Готово"), "Готово");
        trackMetaText.setText(meta);
        playPauseButton.setText(status.optBoolean("playing", false) ? "Пауза" : "Играть");
        if (targetChanged) {
            updateTargetButtons();
        }

        long lengthMs = parseLong(status.opt("length_ms"), 0L);
        long positionMs = parseLong(status.opt("position_ms"), 0L);
        lastLengthMs = lengthMs;
        if (!ignoreTimelineCallback) {
            ignoreTimelineCallback = true;
            timelineSeek.setProgress(lengthMs <= 0 ? 0 : (int) ((positionMs * timelineSeek.getMax()) / Math.max(1L, lengthMs)));
            ignoreTimelineCallback = false;
        }
        timelineValueText.setText(nonEmpty(status.optString("position_text", "0:00"), "0:00"));

        int volume = status.optInt("volume", volumeSeek.getProgress());
        if (!ignoreVolumeCallback) {
            ignoreVolumeCallback = true;
            volumeSeek.setProgress(volume);
            ignoreVolumeCallback = false;
        }
        volumeValueText.setText(volume + "%");

        outputDevices.clear();
        if ("pc".equals(playbackTarget)) {
            JSONArray devices = status.optJSONArray("output_devices");
            if (devices != null) {
                for (int i = 0; i < devices.length(); i++) {
                    String value = devices.optString(i, "");
                    if (!value.isEmpty()) {
                        outputDevices.add(value);
                    }
                }
            }
        } else {
            outputDevices.add("Телефон");
        }
        if (outputDevices.isEmpty()) {
            outputDevices.add("Телефон");
        }
        String selectedOutput = status.optString("output_device", outputDevices.get(0));
        String outputKey = playbackTarget + "|" + selectedOutput + "|" + outputDevices.toString();
        if (!outputKey.equals(lastOutputKey)) {
            lastOutputKey = outputKey;
            updateOutputSpinner(selectedOutput);
        }

        if ("pc".equals(playbackTarget)) {
            if (targetChanged || mediaPlayer != null || audioVisualizer != null) {
                releasePlayer();
            }
            applyRemoteVisualizer(status.optJSONObject("visualizer"));
        } else {
            maybeSyncMobilePlayback(status);
            applyLocalVisualizer();
        }
        renderLibrary();

        JSONObject fridayReply = status.optJSONObject("friday_reply");
        if (fridayReply != null && !TextUtils.isEmpty(fridayReply.optString("text", ""))) {
            appendFridayLog("Пятница: " + fridayReply.optString("text", ""));
        }
        statusText.setText(("pc".equals(playbackTarget) ? "Компьютер" : "Телефон") + " · " + nonEmpty(status.optString("state", "Готово"), "Готово"));
    }

    private void maybeSyncMobilePlayback(JSONObject status) {
        int statusIndex = status.optInt("current_index", -1);
        boolean shouldPlay = status.optBoolean("playing", false);
        boolean shouldPause = status.optBoolean("paused", false);
        if (statusIndex >= 0 && statusIndex != localTrackIndex && statusIndex < tracks.size()) {
            startMobilePlayback(statusIndex, shouldPlay);
            return;
        }
        if (mediaPlayer == null || localPreparing) {
            return;
        }
        if (shouldPause && mediaPlayer.isPlaying()) {
            mediaPlayer.pause();
        } else if (shouldPlay && !mediaPlayer.isPlaying()) {
            try {
                mediaPlayer.start();
            } catch (Exception ignored) {
            }
        }
        int desiredMs = status.optInt("position_ms", 0);
        int currentMs = safeCurrentPosition();
        if (Math.abs(desiredMs - currentMs) > 1400) {
            try {
                mediaPlayer.seekTo(Math.max(0, desiredMs));
            } catch (Exception ignored) {
            }
        }
    }

    private void startMobilePlayback(int index, boolean autoPlay) {
        if (index < 0 || index >= tracks.size()) {
            return;
        }
        releasePlayer();
        localPreparing = true;
        localPlayRequested = autoPlay;
        localTrackIndex = index;
        try {
            MediaPlayer player = new MediaPlayer();
            player.setAudioAttributes(
                    new AudioAttributes.Builder()
                            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                            .setUsage(AudioAttributes.USAGE_MEDIA)
                            .build()
            );
            Map<String, String> headers = new LinkedHashMap<>();
            if (!authToken.isEmpty()) {
                headers.put("Authorization", "Bearer " + authToken);
            }
            player.setDataSource(this, Uri.parse(REMOTE_URL + "api/media?token=" + encodedControlToken() + "&index=" + index), headers);
            player.setOnPreparedListener(mp -> {
                mediaPlayer = mp;
                localPreparing = false;
                float value = volumeSeek.getProgress() / 100f;
                mp.setVolume(value, value);
                setupAudioVisualizer(mp.getAudioSessionId());
                if (localPlayRequested) {
                    mp.start();
                }
                syncLocalState(true);
            });
            player.setOnCompletionListener(mp -> {
                control("next");
                syncLocalState(true);
            });
            player.setOnErrorListener((mp, what, extra) -> {
                statusText.setText("Ошибка проигрывания на телефоне.");
                releasePlayer();
                return true;
            });
            player.prepareAsync();
            mediaPlayer = player;
        } catch (Exception exc) {
            localPreparing = false;
            statusText.setText("Не смог открыть трек: " + exc.getMessage());
            releasePlayer();
        }
    }

    private void syncLocalState(boolean force) {
        if (syncingLocalState || controlToken.isEmpty() || !"mobile".equals(playbackTarget)) {
            return;
        }
        final JSONObject payload = buildLocalStatePayload();
        final String payloadText = payload.toString();
        if (!force && payloadText.equals(lastLocalSyncPayload)) {
            return;
        }
        lastLocalSyncPayload = payloadText;
        syncingLocalState = true;
        new Thread(() -> {
            try {
                postJson("api/mobile_sync", payload, true);
            } catch (Exception ignored) {
            } finally {
                syncingLocalState = false;
            }
        }, "holyhub-mobile-sync").start();
    }

    private JSONObject buildLocalStatePayload() {
        JSONObject payload = new JSONObject();
        try {
            payload.put("token", controlToken);
            payload.put("current_index", localTrackIndex >= 0 ? localTrackIndex : JSONObject.NULL);
            payload.put("title", localTrackIndex >= 0 && localTrackIndex < tracks.size()
                    ? tracks.get(localTrackIndex).optString("title", "")
                    : "");
            boolean playing = mediaPlayer != null && !localPreparing && mediaPlayer.isPlaying();
            boolean paused = mediaPlayer != null && !localPreparing && !mediaPlayer.isPlaying() && safeCurrentPosition() > 0;
            int positionMs = safeCurrentPosition();
            int lengthMs = safeDuration();
            payload.put("playing", playing);
            payload.put("paused", paused);
            payload.put("position_ms", positionMs);
            payload.put("length_ms", lengthMs);
            payload.put("state", mediaPlayer == null ? "Готово" : (playing ? "Играет" : "Пауза"));
            JSONObject visualizer = new JSONObject();
            JSONArray levels = new JSONArray();
            for (float level : localVisualizerLevels) {
                levels.put((double) level);
            }
            visualizer.put("levels", levels);
            visualizer.put("pulse", (double) visualizerPulse);
            visualizer.put("frame_ms", 16);
            visualizer.put("pointer", JSONObject.NULL);
            visualizer.put("ripples", new JSONArray());
            payload.put("visualizer", visualizer);
        } catch (Exception ignored) {
        }
        return payload;
    }

    private void setupAudioVisualizer(int audioSessionId) {
        releaseAudioVisualizer();
        try {
            audioVisualizer = new Visualizer(audioSessionId);
            audioVisualizer.setCaptureSize(Visualizer.getCaptureSizeRange()[1]);
            audioVisualizer.setDataCaptureListener(new Visualizer.OnDataCaptureListener() {
                @Override
                public void onWaveFormDataCapture(Visualizer visualizer, byte[] waveform, int samplingRate) {
                    updateLocalLevels(waveform);
                }

                @Override
                public void onFftDataCapture(Visualizer visualizer, byte[] fft, int samplingRate) {
                }
            }, Visualizer.getMaxCaptureRate(), true, false);
            audioVisualizer.setEnabled(true);
        } catch (Exception ignored) {
            releaseAudioVisualizer();
        }
    }

    private void updateLocalLevels(byte[] waveform) {
        if (waveform == null || waveform.length == 0) {
            return;
        }
        int slices = localVisualizerLevels.length;
        float max = 0.04f;
        for (int i = 0; i < slices; i++) {
            int start = (i * waveform.length) / slices;
            int end = Math.max(start + 1, ((i + 1) * waveform.length) / slices);
            float sum = 0f;
            for (int j = start; j < end; j++) {
                sum += Math.abs(waveform[j]) / 128f;
            }
            float level = Math.min(1f, sum / (end - start));
            localVisualizerLevels[i] = level;
            if (level > max) {
                max = level;
            }
        }
        visualizerPulse = max;
        handler.post(this::applyLocalVisualizer);
    }

    private void applyLocalVisualizer() {
        if (visualizerView != null) {
            visualizerView.setLevels(localVisualizerLevels, visualizerPulse);
        }
    }

    private void applyRemoteVisualizer(JSONObject visualizer) {
        if (visualizer == null) {
            return;
        }
        JSONArray levels = visualizer.optJSONArray("levels");
        for (int i = 0; i < remoteVisualizerLevels.length; i++) {
            remoteVisualizerLevels[i] = levels != null && i < levels.length() ? (float) levels.optDouble(i, 0.04) : 0.04f;
        }
        visualizerPulse = (float) visualizer.optDouble("pulse", 0.04);
        if (visualizerView != null) {
            visualizerView.setRemoteEffects(visualizer);
            visualizerView.setLevels(remoteVisualizerLevels, visualizerPulse);
        }
    }

    private void updateTargetButtons() {
        boolean mobile = "mobile".equals(playbackTarget);
        styleToggleButton(targetMobileButton, mobile);
        styleToggleButton(targetPcButton, !mobile);
        if (searchInput != null) {
            searchInput.setEnabled(mobile);
            searchButton.setEnabled(mobile);
            searchSourceSpinner.setEnabled(mobile);
            if (uploadButton != null) {
                uploadButton.setEnabled(mobile);
            }
        }
        if (outputSpinner != null) {
            outputSpinner.setEnabled(!mobile);
        }
        if (outputRow != null) {
            outputRow.setVisibility(mobile ? View.GONE : View.VISIBLE);
        }
        if (targetHintText != null) {
            targetHintText.setText(mobile
                    ? "Телефон играет музыку из серверной библиотеки."
                    : "Компьютер играет локальную музыку. Поиск скрыт.");
        }
        updateProfileSummary();
        updateSettingsSummary();
        showMusicSection(currentMusicSection);
    }

    private void updateOutputSpinner(String selected) {
        isUpdatingOutputSpinner = true;
        outputAdapter.notifyDataSetChanged();
        int index = outputDevices.indexOf(selected);
        if (index < 0) {
            index = 0;
        }
        if (index >= 0 && index < outputDevices.size()) {
            outputSpinner.setSelection(index, false);
        }
        isUpdatingOutputSpinner = false;
    }

    private void renderSearchResults() {
        searchResultsList.removeAllViews();
        if (!"mobile".equals(playbackTarget)) {
            addEmptyLabel(searchResultsList, "Поиск скрыт в режиме ПК.");
            return;
        }
        if (searchResults.isEmpty()) {
            addEmptyLabel(searchResultsList, "Результаты появятся здесь.");
            return;
        }
        for (int i = 0; i < searchResults.size(); i++) {
            JSONObject item = searchResults.get(i);
            LinearLayout row = itemCard();
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.addView(trackTextBlock(
                    nonEmpty(item.optString("title", ""), "Без названия"),
                    joinMeta(item.optString("creator", ""), item.optString("source", ""))
            ), new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
            final int index = i;
            Button download = makeButton("Скачать", accent, text, false);
            download.setOnClickListener(v -> downloadSearchResult(index));
            row.addView(download);
            addWithMargin(searchResultsList, row, i == 0 ? 0 : 8);
        }
    }

    private void renderLibrary() {
        String key = libraryRenderKey();
        if (key.equals(lastRenderedLibraryKey)) {
            return;
        }
        lastRenderedLibraryKey = key;
        libraryList.removeAllViews();
        favoriteFilterButton.setText(favoriteOnly ? "Только любимые" : "Все треки");
        updateProfileSummary();
        ArrayList<JSONObject> visible = new ArrayList<>();
        for (JSONObject track : tracks) {
            if (!favoriteOnly || track.optBoolean("favorite", false)) {
                visible.add(track);
            }
        }
        if (visible.isEmpty()) {
            addEmptyLabel(libraryList, "pc".equals(playbackTarget)
                    ? "Компьютер пока не прислал библиотеку."
                    : "Пока пусто. Откройте «Добавить» или дождитесь автоимпорта с ПК.");
            return;
        }
        for (int visibleIndex = 0; visibleIndex < visible.size(); visibleIndex++) {
            JSONObject track = visible.get(visibleIndex);
            final int index = track.optInt("id", visibleIndex);
            LinearLayout row = itemCard();
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            if (index == currentIndex) {
                row.setBackground(rounded(Color.rgb(48, 43, 42), accent, 8));
            }
            TextView num = makeText(String.format(Locale.ROOT, "%02d", visibleIndex + 1), gold, 13, true);
            num.setPadding(0, 0, dp(10), 0);
            row.addView(num);
            row.addView(trackTextBlock(
                    nonEmpty(track.optString("title", ""), "Без названия"),
                    nonEmpty(track.optString("duration_text", formatTime(track.optInt("duration_ms", 0))), "0:00")
            ), new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
            Button favorite = makeButton(track.optBoolean("favorite", false) ? "♥" : "♡", panel2, track.optBoolean("favorite", false) ? gold : muted, true);
            favorite.setOnClickListener(v -> toggleFavorite(index));
            row.addView(favorite);
            row.setOnClickListener(v -> playTrack(index));
            addWithMargin(libraryList, row, visibleIndex == 0 ? 0 : 8);
        }
    }

    private String libraryRenderKey() {
        StringBuilder builder = new StringBuilder();
        builder.append(playbackTarget).append('|')
                .append(currentIndex).append('|')
                .append(favoriteOnly).append('|')
                .append(tracks.size());
        for (JSONObject track : tracks) {
            builder.append('|')
                    .append(track.optInt("id", -1))
                    .append(':')
                    .append(track.optString("title", ""))
                    .append(':')
                    .append(track.optString("duration_text", ""))
                    .append(':')
                    .append(track.optBoolean("favorite", false));
        }
        return builder.toString();
    }

    private void logout() {
        clearSession();
        releasePlayer();
        handler.removeCallbacks(pollRunnable);
        showAuthState("Вы вышли из аккаунта.");
    }

    private void clearSession() {
        authToken = "";
        controlToken = "";
        currentUsername = "";
        currentPage = "music";
        prefs().edit()
                .remove(FridayVoiceService.PREF_AUTH_TOKEN)
                .remove(PREF_CONTROL_TOKEN)
                .remove(PREF_CURRENT_USER)
                .apply();
        tracks.clear();
        searchResults.clear();
        lastRenderedLibraryKey = "";
        lastOutputKey = "";
        lastLocalSyncPayload = "";
    }

    private void showAuthState(String status) {
        authScroll.setVisibility(View.VISIBLE);
        contentHost.setVisibility(View.GONE);
        if (bottomNav != null) {
            bottomNav.setVisibility(View.GONE);
        }
        setAuthBusy(false, status);
    }

    private void showContentState() {
        authScroll.setVisibility(View.GONE);
        contentHost.setVisibility(View.VISIBLE);
        if (bottomNav != null) {
            bottomNav.setVisibility(View.VISIBLE);
        }
        if (userNameText != null) {
            userNameText.setText(currentUsername);
        }
        updateTargetButtons();
        renderSearchResults();
        renderLibrary();
        updateProfileSummary();
        updateSettingsSummary();
        showPage(currentPage);
    }

    private void showPage(String page) {
        currentPage = page == null ? "music" : page;
        if (musicPage != null) {
            musicPage.setVisibility("music".equals(currentPage) ? View.VISIBLE : View.GONE);
        }
        if (profilePage != null) {
            profilePage.setVisibility("profile".equals(currentPage) ? View.VISIBLE : View.GONE);
        }
        if (settingsPage != null) {
            settingsPage.setVisibility("settings".equals(currentPage) ? View.VISIBLE : View.GONE);
        }
        styleToggleButton(musicNavButton, "music".equals(currentPage));
        styleToggleButton(profileNavButton, "profile".equals(currentPage));
        styleToggleButton(settingsNavButton, "settings".equals(currentPage));
    }

    private void showMusicSection(String section) {
        currentMusicSection = section == null ? "player" : section;
        if (!"mobile".equals(playbackTarget) && "search".equals(currentMusicSection)) {
            currentMusicSection = "library";
        }
        if (musicPlayerPage != null) {
            musicPlayerPage.setVisibility("player".equals(currentMusicSection) ? View.VISIBLE : View.GONE);
        }
        if (musicLibraryPage != null) {
            musicLibraryPage.setVisibility("library".equals(currentMusicSection) ? View.VISIBLE : View.GONE);
        }
        if (musicSearchPage != null) {
            musicSearchPage.setVisibility("mobile".equals(playbackTarget) && "search".equals(currentMusicSection) ? View.VISIBLE : View.GONE);
        }
        if (searchSectionButton != null) {
            searchSectionButton.setVisibility("mobile".equals(playbackTarget) ? View.VISIBLE : View.GONE);
        }
        styleToggleButton(playerSectionButton, "player".equals(currentMusicSection));
        styleToggleButton(librarySectionButton, "library".equals(currentMusicSection));
        styleToggleButton(searchSectionButton, "search".equals(currentMusicSection) && "mobile".equals(playbackTarget));
    }

    private void requestLibrarySync(String direction) {
        if (controlToken == null || controlToken.isEmpty()) {
            statusText.setText("Сначала войдите в аккаунт.");
            return;
        }
        setSyncStatus("Ставлю синхронизацию в очередь...");
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("token", controlToken);
                payload.put("direction", direction);
                postJson("api/sync_library", payload, true);
                handler.post(() -> {
                    setSyncStatus("Запрос отправлен на ПК.");
                    statusText.setText("Синхронизация запущена.");
                });
            } catch (Exception exc) {
                handler.post(() -> {
                    setSyncStatus("Не вышло: " + exc.getMessage());
                    statusText.setText("Синхронизация не удалась.");
                });
            }
        }, "holyhub-sync-request").start();
    }

    private void setSyncStatus(String value) {
        if (syncStatusText != null) {
            syncStatusText.setText(value);
        }
        for (TextView label : syncStatusLabels) {
            if (label != null) {
                label.setText(value);
            }
        }
    }

    private void updateProfileSummary() {
        if (profileUserValueText != null) {
            profileUserValueText.setText(nonEmpty(currentUsername, "-"));
        }
        if (profileTargetValueText != null) {
            profileTargetValueText.setText("pc".equals(playbackTarget) ? "Компьютер" : "Телефон");
        }
        int favoriteCount = 0;
        for (JSONObject track : tracks) {
            if (track.optBoolean("favorite", false)) {
                favoriteCount++;
            }
        }
        if (profileLibraryValueText != null) {
            profileLibraryValueText.setText("Треков: " + tracks.size());
        }
        if (profileFavoriteValueText != null) {
            profileFavoriteValueText.setText("Любимых: " + favoriteCount);
        }
    }

    private void updateSettingsSummary() {
        if (settingsVoiceValueText != null) {
            settingsVoiceValueText.setText(prefs().getBoolean(FridayVoiceService.PREF_VOICE_ENABLED, true) ? "Включен" : "Выключен");
        }
        if (settingsServerValueText != null) {
            settingsServerValueText.setText(REMOTE_URL);
        }
        if (settingsVersionValueText != null) {
            settingsVersionValueText.setText(getAppVersionLabel());
        }
        if (settingsSessionValueText != null) {
            settingsSessionValueText.setText(authToken.isEmpty() ? "Не авторизован" : "Аккаунт: " + nonEmpty(currentUsername, "-"));
        }
    }

    private String getAppVersionLabel() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception ignored) {
            return "unknown";
        }
    }

    private void setAuthBusy(boolean busy, String status) {
        loginButton.setEnabled(!busy);
        registerButton.setEnabled(!busy);
        if (status != null) {
            statusText.setText(status);
        }
    }

    private void saveAuthToken(String value) {
        authToken = value == null ? "" : value;
        prefs().edit().putString(FridayVoiceService.PREF_AUTH_TOKEN, authToken).apply();
    }

    private SharedPreferences prefs() {
        return getSharedPreferences(FridayVoiceService.PREFS, MODE_PRIVATE);
    }

    private JSONObject getJson(String path) throws Exception {
        URL url = new URL(REMOTE_URL + path);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("GET");
            connection.setConnectTimeout(7000);
            connection.setReadTimeout(7000);
            connection.setUseCaches(false);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "Holy-Hub-Native-Android");
            addAuthHeader(connection);
            int code = connection.getResponseCode();
            InputStream input = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
            String body = readAll(input);
            JSONObject response = body.isEmpty() ? new JSONObject() : new JSONObject(body);
            if (code >= 400 || !response.optBoolean("ok", false)) {
                throw new RuntimeException(response.optString("error", "HTTP " + code));
            }
            return response;
        } finally {
            connection.disconnect();
        }
    }

    private JSONObject postJson(String path, JSONObject payload, boolean withAuth) throws Exception {
        URL url = new URL(REMOTE_URL + path);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(8000);
            connection.setReadTimeout(8000);
            connection.setUseCaches(false);
            connection.setDoInput(true);
            connection.setDoOutput(true);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "Holy-Hub-Native-Android");
            if (withAuth) {
                addAuthHeader(connection);
            }
            byte[] bytes = payload.toString().getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(bytes.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(bytes);
                output.flush();
            }
            int code = connection.getResponseCode();
            InputStream input = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
            String body = readAll(input);
            JSONObject response = body.isEmpty() ? new JSONObject() : new JSONObject(body);
            if (code >= 400 || !response.optBoolean("ok", false)) {
                throw new RuntimeException(response.optString("error", "HTTP " + code));
            }
            return response;
        } finally {
            connection.disconnect();
        }
    }

    private JSONObject postBinary(String path, byte[] bytes, String contentType) throws Exception {
        URL url = new URL(REMOTE_URL + path);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(12000);
            connection.setReadTimeout(12000);
            connection.setUseCaches(false);
            connection.setDoInput(true);
            connection.setDoOutput(true);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Content-Type", contentType);
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "Holy-Hub-Native-Android");
            addAuthHeader(connection);
            connection.setFixedLengthStreamingMode(bytes.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(bytes);
                output.flush();
            }
            int code = connection.getResponseCode();
            InputStream input = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
            String body = readAll(input);
            JSONObject response = body.isEmpty() ? new JSONObject() : new JSONObject(body);
            if (code >= 400 || !response.optBoolean("ok", false)) {
                throw new RuntimeException(response.optString("error", "HTTP " + code));
            }
            return response;
        } finally {
            connection.disconnect();
        }
    }

    private byte[] readUriBytes(Uri uri) throws Exception {
        try (InputStream input = getContentResolver().openInputStream(uri);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            if (input == null) {
                throw new RuntimeException("Не удалось открыть файл.");
            }
            byte[] buffer = new byte[1024 * 64];
            int read;
            int total = 0;
            while ((read = input.read(buffer)) != -1) {
                total += read;
                if (total > MAX_UPLOAD_BYTES) {
                    throw new RuntimeException("Файл слишком большой для загрузки.");
                }
                output.write(buffer, 0, read);
            }
            return output.toByteArray();
        }
    }

    private String resolveDisplayName(Uri uri) {
        String fallback = "track.mp3";
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) {
                    String value = cursor.getString(index);
                    if (!TextUtils.isEmpty(value)) {
                        return value;
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (cursor != null) {
                cursor.close();
            }
        }
        String last = uri.getLastPathSegment();
        return TextUtils.isEmpty(last) ? fallback : last;
    }

    private String urlEncode(String value) {
        try {
            return URLEncoder.encode(value == null ? "" : value, "UTF-8");
        } catch (Exception ignored) {
            return value == null ? "" : value;
        }
    }

    private void addAuthHeader(HttpURLConnection connection) {
        if (!TextUtils.isEmpty(authToken)) {
            connection.setRequestProperty("Authorization", "Bearer " + authToken);
        }
    }

    private String readAll(InputStream input) throws Exception {
        if (input == null) {
            return "";
        }
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int read;
        while ((read = input.read(buffer)) != -1) {
            output.write(buffer, 0, read);
        }
        return output.toString(StandardCharsets.UTF_8.name());
    }

    private void toggleFridayVoice() {
        SharedPreferences prefs = prefs();
        boolean enabled = !prefs.getBoolean(FridayVoiceService.PREF_VOICE_ENABLED, true);
        prefs.edit().putBoolean(FridayVoiceService.PREF_VOICE_ENABLED, enabled).apply();
        updateFridayVoiceButton();
        appendFridayLog(enabled ? "Голос Пятницы на телефоне включён." : "Голос Пятницы на телефоне выключен.");
    }

    private void updateFridayVoiceButton() {
        if (voiceButton == null) {
            return;
        }
        boolean enabled = prefs().getBoolean(FridayVoiceService.PREF_VOICE_ENABLED, true);
        voiceButton.setText(enabled ? "Голос вкл" : "Голос выкл");
    }

    private void showFridayTerminalDialog() {
        if (fridayTerminalDialog != null && fridayTerminalDialog.isShowing()) {
            fridayTerminalDialog.show();
            return;
        }

        ScrollView terminalScroll = new ScrollView(this);
        terminalScroll.setBackgroundColor(Color.rgb(24, 24, 24));
        terminalScroll.setPadding(dp(10), dp(8), dp(10), dp(8));
        fridayTerminal = makeText(fridayLog.toString(), Color.rgb(224, 220, 214), 12, false);
        fridayTerminal.setTypeface(Typeface.MONOSPACE);
        terminalScroll.addView(fridayTerminal, new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT
        ));

        fridayTerminalDialog = new AlertDialog.Builder(this)
                .setTitle("Терминал Пятницы")
                .setView(terminalScroll)
                .setPositiveButton("Закрыть", null)
                .create();
        fridayTerminalDialog.setOnDismissListener(dialog -> fridayTerminal = null);
        fridayTerminalDialog.show();
    }

    private void appendFridayLog(String line) {
        handler.post(() -> {
            String clean = line == null ? "" : line.trim();
            if (clean.isEmpty()) {
                return;
            }
            String timestamp = new SimpleDateFormat("HH:mm:ss", Locale.ROOT).format(new Date());
            fridayLog.append("[").append(timestamp).append("] ").append(clean).append("\n");
            String[] lines = fridayLog.toString().split("\n");
            if (lines.length > 28) {
                fridayLog.setLength(0);
                for (int i = Math.max(0, lines.length - 28); i < lines.length; i++) {
                    if (!lines[i].isEmpty()) {
                        fridayLog.append(lines[i]).append("\n");
                    }
                }
            }
            if (fridayTerminal != null) {
                fridayTerminal.setText(fridayLog.toString());
            }
        });
    }

    private void releasePlayer() {
        localPreparing = false;
        localTrackIndex = -1;
        if (mediaPlayer != null) {
            try {
                mediaPlayer.stop();
            } catch (Exception ignored) {
            }
            try {
                mediaPlayer.release();
            } catch (Exception ignored) {
            }
            mediaPlayer = null;
        }
        releaseAudioVisualizer();
        localVisualizerLevels = new float[64];
        applyLocalVisualizer();
    }

    private void releaseAudioVisualizer() {
        if (audioVisualizer != null) {
            try {
                audioVisualizer.setEnabled(false);
            } catch (Exception ignored) {
            }
            try {
                audioVisualizer.release();
            } catch (Exception ignored) {
            }
            audioVisualizer = null;
        }
    }

    private int safeCurrentPosition() {
        try {
            return mediaPlayer != null ? mediaPlayer.getCurrentPosition() : 0;
        } catch (Exception ignored) {
            return 0;
        }
    }

    private int safeDuration() {
        try {
            return mediaPlayer != null ? mediaPlayer.getDuration() : 0;
        } catch (Exception ignored) {
            return 0;
        }
    }

    private String encodedControlToken() {
        try {
            return URLEncoder.encode(controlToken, "UTF-8");
        } catch (Exception ignored) {
            return controlToken;
        }
    }

    private static long parseLong(Object value, long fallback) {
        if (value instanceof Number) {
            return ((Number) value).longValue();
        }
        try {
            return Long.parseLong(String.valueOf(value));
        } catch (Exception ignored) {
            return fallback;
        }
    }

    private String progressToTime(int progress) {
        long lengthMs = lastLengthMs;
        long millis = lengthMs <= 0 ? 0 : (lengthMs * progress) / Math.max(1, timelineSeek.getMax());
        return formatTime((int) millis);
    }

    private void replaceJsonList(ArrayList<JSONObject> target, JSONArray source) {
        target.clear();
        if (source == null) {
            return;
        }
        for (int i = 0; i < source.length(); i++) {
            JSONObject item = source.optJSONObject(i);
            if (item != null) {
                target.add(item);
            }
        }
    }

    private String searchSourceKey() {
        int position = searchSourceSpinner.getSelectedItemPosition();
        if (position < 0 || position >= searchSourceLabels.size()) {
            return "archive_audio";
        }
        return new ArrayList<>(searchSourceLabels.keySet()).get(position);
    }

    private String nonEmpty(String value, String fallback) {
        return TextUtils.isEmpty(value) ? fallback : value;
    }

    private String joinMeta(String left, String right) {
        LinkedHashSet<String> parts = new LinkedHashSet<>();
        if (!TextUtils.isEmpty(left)) {
            parts.add(left);
        }
        if (!TextUtils.isEmpty(right)) {
            parts.add(right);
        }
        return TextUtils.join(" · ", parts);
    }

    private String textOf(EditText input) {
        return input == null ? "" : input.getText().toString().trim();
    }

    private String formatTime(int ms) {
        int total = Math.max(0, ms / 1000);
        int minutes = total / 60;
        int seconds = total % 60;
        return String.format(Locale.ROOT, "%d:%02d", minutes, seconds);
    }

    private LinearLayout panelCard() {
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        view.setBackground(rounded(panel, line, 8));
        return view;
    }

    private LinearLayout itemCard() {
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        view.setPadding(dp(10), dp(10), dp(10), dp(10));
        view.setBackground(rounded(panel2, line, 8));
        return view;
    }

    private TextView sectionTitle(String value) {
        return makeText(value, text, 14, true);
    }

    private void addMetaLine(LinearLayout parent, String value, boolean topGap) {
        TextView view = makeText(value, muted, 12, false);
        view.setPadding(0, topGap ? dp(10) : dp(4), 0, 0);
        parent.addView(view, matchWidth());
    }

    private TextView makeText(String value, int color, int sp, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextColor(color);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        view.setTypeface(Typeface.DEFAULT, bold ? Typeface.BOLD : Typeface.NORMAL);
        return view;
    }

    private EditText makeInput(String hint, boolean password) {
        EditText input = new EditText(this);
        input.setHint(hint);
        input.setHintTextColor(dim);
        input.setTextColor(text);
        input.setBackground(rounded(Color.rgb(21, 21, 24), line, 8));
        input.setPadding(dp(12), dp(12), dp(12), dp(12));
        input.setInputType(password
                ? (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD)
                : InputType.TYPE_CLASS_TEXT);
        return input;
    }

    private Button makeButton(String textValue, int fillColor, int textColor, boolean outlined) {
        Button button = new Button(this);
        button.setAllCaps(false);
        button.setText(textValue);
        button.setTextColor(textColor);
        button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        button.setTypeface(Typeface.DEFAULT_BOLD);
        button.setMinWidth(0);
        button.setMinimumWidth(0);
        button.setMinHeight(dp(38));
        button.setMinimumHeight(dp(38));
        button.setPadding(dp(10), dp(7), dp(10), dp(7));
        button.setBackground(rounded(fillColor, outlined ? line : fillColor, 8));
        return button;
    }

    private void styleToggleButton(Button button, boolean active) {
        if (button == null) {
            return;
        }
        button.setBackground(rounded(active ? accent : panel2, active ? accent : line, 8));
        button.setTextColor(text);
    }

    private GradientDrawable rounded(int fillColor, int strokeColor, int radiusDp) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fillColor);
        drawable.setCornerRadius(dp(radiusDp));
        drawable.setStroke(dp(1), strokeColor);
        return drawable;
    }

    private LinearLayout trackTextBlock(String title, String subtitle) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        TextView titleView = makeText(title, text, 14, true);
        titleView.setSingleLine(true);
        titleView.setEllipsize(TextUtils.TruncateAt.END);
        TextView subtitleView = makeText(subtitle, muted, 12, false);
        subtitleView.setPadding(0, dp(3), 0, 0);
        box.addView(titleView, matchWidth());
        box.addView(subtitleView, matchWidth());
        return box;
    }

    private void addEmptyLabel(LinearLayout parent, String textValue) {
        TextView textView = makeText(textValue, muted, 13, false);
        textView.setPadding(0, dp(4), 0, dp(4));
        parent.addView(textView, matchWidth());
    }

    private void addWithMargin(LinearLayout parent, View child, int topMarginDp) {
        LinearLayout.LayoutParams params = matchWidth();
        params.topMargin = dp(topMarginDp);
        parent.addView(child, params);
    }

    private LinearLayout.LayoutParams matchWidth() {
        return new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        );
    }

    private LinearLayout.LayoutParams wrapParams() {
        return new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
        );
    }

    private LinearLayout.LayoutParams topMargin(LinearLayout.LayoutParams params, int topMarginDp) {
        params.topMargin = dp(topMarginDp);
        return params;
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(pollRunnable);
        handler.removeCallbacks(localSyncRunnable);
        releasePlayer();
        try {
            unregisterReceiver(fridayLogReceiver);
        } catch (IllegalArgumentException ignored) {
        }
        super.onDestroy();
    }

    public static class MusicVisualizerView extends View {
        private final Paint fillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint strokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint pointPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint linePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path shapePath = new Path();
        private float[] levels = new float[64];
        private float pulse = 0.04f;
        private TouchCallback touchCallback;
        private float touchX = -1f;
        private float touchY = -1f;
        private float remoteTouchXRatio = -1f;
        private float remoteTouchYRatio = -1f;
        private final ArrayList<float[]> remoteRipples = new ArrayList<>();

        public MusicVisualizerView(Context context) {
            super(context);
            init();
        }

        public MusicVisualizerView(Context context, AttributeSet attrs) {
            super(context, attrs);
            init();
        }

        private void init() {
            fillPaint.setColor(Color.rgb(217, 100, 89));
            fillPaint.setStyle(Paint.Style.FILL);
            strokePaint.setColor(Color.rgb(234, 216, 183));
            strokePaint.setStrokeWidth(dp(getContext(), 2));
            strokePaint.setStyle(Paint.Style.STROKE);
            pointPaint.setColor(Color.rgb(242, 240, 237));
            linePaint.setColor(Color.rgb(38, 38, 42));
            linePaint.setStrokeWidth(dp(getContext(), 1));
        }

        public void setLevels(float[] values, float newPulse) {
            if (values == null) {
                return;
            }
            levels = values.clone();
            pulse = newPulse;
            postInvalidateOnAnimation();
        }

        public void setRemoteEffects(JSONObject visualizer) {
            remoteTouchXRatio = -1f;
            remoteTouchYRatio = -1f;
            remoteRipples.clear();
            if (visualizer == null) {
                return;
            }
            JSONObject pointer = visualizer.optJSONObject("pointer");
            if (pointer != null) {
                remoteTouchXRatio = (float) pointer.optDouble("x", -1.0);
                remoteTouchYRatio = (float) pointer.optDouble("y", -1.0);
            }
            JSONArray ripples = visualizer.optJSONArray("ripples");
            if (ripples != null) {
                for (int i = 0; i < ripples.length(); i++) {
                    JSONObject ripple = ripples.optJSONObject(i);
                    if (ripple == null) {
                        continue;
                    }
                    remoteRipples.add(new float[]{
                            (float) ripple.optDouble("x", 0.5),
                            (float) ripple.optDouble("y", 0.5),
                            (float) ripple.optDouble("age", 0.0),
                            (float) ripple.optDouble("life", 1.0),
                            (float) ripple.optDouble("strength", 1.0),
                    });
                }
            }
        }

        public void setTouchCallback(TouchCallback callback) {
            touchCallback = callback;
        }

        @Override
        protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float width = getWidth();
            float height = getHeight();
            canvas.drawColor(Color.rgb(21, 21, 24));
            float center = height / 2f;
            canvas.drawLine(dp(getContext(), 14), center, width - dp(getContext(), 14), center, linePaint);
            if (levels.length == 0) {
                return;
            }
            shapePath.reset();
            for (int i = 0; i < levels.length; i++) {
                float x = dp(getContext(), 14) + i * ((width - dp(getContext(), 28)) / Math.max(1, levels.length - 1));
                float level = Math.max(0.03f, Math.min(1f, levels[i]));
                float boost = dp(getContext(), 8) + level * height * 0.35f + pulse * height * 0.08f;
                float y = center - boost;
                if (i == 0) {
                    shapePath.moveTo(x, y);
                } else {
                    shapePath.lineTo(x, y);
                }
            }
            for (int i = levels.length - 1; i >= 0; i--) {
                float x = dp(getContext(), 14) + i * ((width - dp(getContext(), 28)) / Math.max(1, levels.length - 1));
                float level = Math.max(0.03f, Math.min(1f, levels[i]));
                float boost = dp(getContext(), 8) + level * height * 0.25f + pulse * height * 0.06f;
                shapePath.lineTo(x, center + boost);
            }
            shapePath.close();
            canvas.drawPath(shapePath, fillPaint);

            Path topLine = new Path();
            for (int i = 0; i < levels.length; i++) {
                float x = dp(getContext(), 14) + i * ((width - dp(getContext(), 28)) / Math.max(1, levels.length - 1));
                float level = Math.max(0.03f, Math.min(1f, levels[i]));
                float boost = dp(getContext(), 8) + level * height * 0.35f + pulse * height * 0.08f;
                float y = center - boost;
                if (i == 0) {
                    topLine.moveTo(x, y);
                } else {
                    topLine.lineTo(x, y);
                }
            }
            canvas.drawPath(topLine, strokePaint);

            for (float[] ripple : remoteRipples) {
                float life = Math.max(1f, ripple[3]);
                float ageRatio = Math.max(0f, Math.min(1f, ripple[2] / life));
                int alpha = Math.max(0, Math.min(180, (int) ((1f - ageRatio) * 150f * Math.max(0.2f, ripple[4]))));
                pointPaint.setColor(Color.rgb(234, 216, 183));
                pointPaint.setAlpha(alpha);
                pointPaint.setStyle(Paint.Style.STROKE);
                pointPaint.setStrokeWidth(dp(getContext(), 2));
                canvas.drawCircle(ripple[0] * width, ripple[1] * height, dp(getContext(), 10) + ageRatio * dp(getContext(), 42), pointPaint);
            }
            pointPaint.setAlpha(255);
            pointPaint.setStyle(Paint.Style.FILL);
            pointPaint.setColor(Color.rgb(242, 240, 237));

            if (remoteTouchXRatio >= 0f && remoteTouchYRatio >= 0f) {
                canvas.drawCircle(remoteTouchXRatio * width, remoteTouchYRatio * height, dp(getContext(), 5), pointPaint);
            }

            if (touchX >= 0 && touchY >= 0) {
                canvas.drawCircle(touchX, touchY, dp(getContext(), 4), pointPaint);
            }
        }

        @Override
        public boolean onTouchEvent(MotionEvent event) {
            float width = Math.max(1f, getWidth());
            float height = Math.max(1f, getHeight());
            touchX = event.getX();
            touchY = event.getY();
            invalidate();
            if (touchCallback != null) {
                String action = "pulse";
                switch (event.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        action = "start";
                        break;
                    case MotionEvent.ACTION_MOVE:
                        action = "move";
                        break;
                    case MotionEvent.ACTION_UP:
                        action = "end";
                        break;
                    case MotionEvent.ACTION_CANCEL:
                        action = "clear";
                        break;
                    default:
                        break;
                }
                touchCallback.onTouch(action, touchX / width, touchY / height);
            }
            if (event.getActionMasked() == MotionEvent.ACTION_UP || event.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                touchX = -1f;
                touchY = -1f;
                invalidate();
            }
            return true;
        }

        private static int dp(Context context, int value) {
            return (int) (value * context.getResources().getDisplayMetrics().density + 0.5f);
        }

        public interface TouchCallback {
            void onTouch(String action, float xRatio, float yRatio);
        }
    }
}
