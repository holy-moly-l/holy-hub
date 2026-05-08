package com.holyhub.remote;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;

public class FridayVoiceService extends Service {
    public static final String ACTION_LOG = "com.holyhub.remote.FRIDAY_LOG";
    public static final String EXTRA_LOG = "log";

    private static final String REMOTE_URL = "http://157.22.195.178:8788/";
    public static final String PREFS = "holyhub_remote";
    public static final String PREF_VOICE_ENABLED = "friday_voice_enabled";
    public static final String PREF_AUTH_TOKEN = "relay_auth_token";
    private static final String CHANNEL_ID = "friday_voice";
    private static final int NOTIFICATION_ID = 77;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable restartRecognition = this::startRecognition;
    private SpeechRecognizer recognizer;
    private boolean listening;
    private boolean recognitionActive;
    private boolean commandSentThisSession;
    private boolean speakingReply;
    private long lastPartialLogAt;
    private int lastReplyId;
    private String phoneToken = "";
    private TextToSpeech tts;

    @Override
    public void onCreate() {
        super.onCreate();
        System.setProperty("http.keepAlive", "false");
        startAsForeground();
        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                tts.setLanguage(new Locale("ru", "RU"));
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override
                    public void onStart(String utteranceId) {
                    }

                    @Override
                    public void onDone(String utteranceId) {
                        finishPhoneSpeech();
                    }

                    @Override
                    public void onError(String utteranceId) {
                        finishPhoneSpeech();
                    }
                });
            }
        });
        startListener();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (!listening) {
            startListener();
        }
        return START_STICKY;
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    private void startAsForeground() {
        createNotificationChannel();
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent pendingIntent = PendingIntent.getActivity(
                this,
                0,
                openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        Notification notification = builder
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .setContentTitle("\u041f\u044f\u0442\u043d\u0438\u0446\u0430 \u0441\u043b\u0443\u0448\u0430\u0435\u0442")
                .setContentText("\u041a\u043e\u043c\u0430\u043d\u0434\u044b \u0441 \u0442\u0435\u043b\u0435\u0444\u043e\u043d\u0430 \u043e\u0442\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0442\u0441\u044f \u043d\u0430 \u041f\u041a")
                .setContentIntent(pendingIntent)
                .setOngoing(true)
                .build();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIFICATION_ID, notification);
        }
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
            return;
        }
        NotificationChannel channel = new NotificationChannel(
                CHANNEL_ID,
                "\u041f\u044f\u0442\u043d\u0438\u0446\u0430",
                NotificationManager.IMPORTANCE_LOW
        );
        channel.setDescription("\u0424\u043e\u043d\u043e\u0432\u043e\u0435 \u0440\u0430\u0441\u043f\u043e\u0437\u043d\u0430\u0432\u0430\u043d\u0438\u0435 \u043a\u043e\u043c\u0430\u043d\u0434");
        NotificationManager manager = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (manager != null) {
            manager.createNotificationChannel(channel);
        }
    }

    private void startListener() {
        if (listening) {
            return;
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            log("\u0420\u0430\u0441\u043f\u043e\u0437\u043d\u0430\u0432\u0430\u043d\u0438\u0435 \u0440\u0435\u0447\u0438 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e.");
            return;
        }
        listening = true;
        recognizer = SpeechRecognizer.createSpeechRecognizer(this);
        recognizer.setRecognitionListener(new RecognitionListener() {
            @Override
            public void onReadyForSpeech(Bundle params) {
                log("\u0424\u043e\u043d\u043e\u0432\u0430\u044f \u041f\u044f\u0442\u043d\u0438\u0446\u0430 \u0441\u043b\u0443\u0448\u0430\u0435\u0442.");
            }

            @Override
            public void onBeginningOfSpeech() {
                log("\u0421\u043b\u044b\u0448\u0443 \u0440\u0435\u0447\u044c...");
            }

            @Override
            public void onRmsChanged(float rmsdB) {
            }

            @Override
            public void onBufferReceived(byte[] buffer) {
            }

            @Override
            public void onEndOfSpeech() {
            }

            @Override
            public void onError(int error) {
                recognitionActive = false;
                if (speakingReply) {
                    return;
                }
                log("\u041e\u0448\u0438\u0431\u043a\u0430 \u0444\u043e\u043d\u043e\u0432\u043e\u0433\u043e \u0441\u043b\u0443\u0448\u0430\u043d\u0438\u044f: " + speechErrorName(error));
                scheduleRestart(error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY ? 1400 : 450);
            }

            @Override
            public void onResults(Bundle results) {
                recognitionActive = false;
                if (speakingReply) {
                    return;
                }
                handleResults(results);
                scheduleRestart(250);
            }

            @Override
            public void onPartialResults(Bundle partialResults) {
                handlePartialResults(partialResults);
            }

            @Override
            public void onEvent(int eventType, Bundle params) {
            }
        });
        startRecognition();
    }

    private void startRecognition() {
        if (!listening || recognitionActive || recognizer == null || speakingReply) {
            return;
        }
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ru-RU");
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "ru-RU");
        intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 5);
        intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        try {
            recognitionActive = true;
            commandSentThisSession = false;
            recognizer.startListening(intent);
        } catch (RuntimeException ignored) {
            recognitionActive = false;
            log("\u041d\u0435 \u0441\u043c\u043e\u0433\u043b\u0430 \u0437\u0430\u043f\u0443\u0441\u0442\u0438\u0442\u044c \u0444\u043e\u043d\u043e\u0432\u043e\u0435 \u0441\u043b\u0443\u0448\u0430\u043d\u0438\u0435.");
            scheduleRestart(1400);
        }
    }

    private void scheduleRestart(long delayMs) {
        handler.removeCallbacks(restartRecognition);
        if (listening) {
            handler.postDelayed(restartRecognition, delayMs);
        }
    }

    private void handleResults(Bundle results) {
        if (results == null || speakingReply) {
            return;
        }
        ArrayList<String> matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (matches == null || matches.isEmpty()) {
            return;
        }
        for (String phrase : matches) {
            log("\u0420\u0430\u0441\u043f\u043e\u0437\u043d\u0430\u043d\u043e: " + phrase);
            if (containsFridayWakeWord(phrase)) {
                sendFridayCommand(phrase);
                return;
            }
        }
    }

    private void handlePartialResults(Bundle results) {
        if (results == null || speakingReply) {
            return;
        }
        ArrayList<String> matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (matches == null || matches.isEmpty()) {
            return;
        }
        long now = System.currentTimeMillis();
        if (now - lastPartialLogAt < 1200) {
            return;
        }
        lastPartialLogAt = now;
        log("\u0421\u043b\u044b\u0448\u0443: " + matches.get(0));
    }

    private boolean containsFridayWakeWord(String phrase) {
        if (phrase == null) {
            return false;
        }
        String lower = phrase.toLowerCase(Locale.ROOT);
        return lower.contains("\u043f\u044f\u0442\u043d\u0438\u0446")
                || lower.contains("\u043f\u0435\u0442\u043d\u0438\u0446")
                || lower.contains("\u043f\u044f\u0442\u043d\u0438\u0441")
                || lower.contains("\u043f\u0435\u0442\u043d\u0438\u0441")
                || lower.contains("\u043f\u044f\u0441\u043d\u0438\u0446")
                || lower.contains("\u043f\u0435\u0441\u043d\u0438\u0446")
                || lower.contains("\u043f\u044f\u0442\u043d\u0435\u0446")
                || lower.contains("\u043f\u0435\u0442\u043d\u0435\u0446")
                || lower.contains("\u043f\u044f\u0442\u043b\u0438\u0446")
                || lower.contains("\u043f\u0435\u0442\u043b\u0438\u0446")
                || lower.contains("friday");
    }

    private void sendFridayCommand(String phrase) {
        final String cleanPhrase = phrase == null ? "" : phrase.trim();
        if (cleanPhrase.isEmpty() || commandSentThisSession) {
            return;
        }
        commandSentThisSession = true;
        log("\u041e\u0442\u043f\u0440\u0430\u0432\u043b\u044f\u044e \u043d\u0430 \u041f\u041a: " + cleanPhrase);
        new Thread(() -> {
            try {
                if (phoneToken.isEmpty() && !pairWithRelay()) {
                    commandSentThisSession = false;
                    return;
                }
                rememberCurrentFridayReply();
                JSONObject payload = new JSONObject();
                payload.put("token", phoneToken);
                payload.put("text", cleanPhrase);
                JSONObject response = postJson("api/friday", payload);
                if (response.optInt("_http_code", 200) == 403) {
                    phoneToken = "";
                    if (pairWithRelay()) {
                        payload.put("token", phoneToken);
                        response = postJson("api/friday", payload);
                    }
                }
                if (response.optBoolean("ok", false)) {
                    log("\u041a\u043e\u043c\u0430\u043d\u0434\u0430 \u0443\u0448\u043b\u0430 \u043d\u0430 \u041f\u041a.");
                    pollForFridayReply();
                } else {
                    log("\u041e\u0442\u0432\u0435\u0442 VPS: " + response.toString());
                    commandSentThisSession = false;
                }
            } catch (Exception exc) {
                log("\u041e\u0448\u0438\u0431\u043a\u0430 \u043e\u0442\u043f\u0440\u0430\u0432\u043a\u0438: " + exc.getMessage());
                phoneToken = "";
                commandSentThisSession = false;
            }
        }).start();
    }

    private boolean fridayVoiceEnabled() {
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        return prefs.getBoolean(PREF_VOICE_ENABLED, true);
    }

    private void speakOnPhone(String text) {
        if (!fridayVoiceEnabled() || tts == null || text == null || text.trim().isEmpty()) {
            return;
        }
        pauseRecognitionForSpeech();
        tts.stop();
        tts.speak(text.trim(), TextToSpeech.QUEUE_FLUSH, null, "holyhub-friday-reply");
    }

    private void pauseRecognitionForSpeech() {
        speakingReply = true;
        handler.removeCallbacks(restartRecognition);
        if (recognizer != null && recognitionActive) {
            try {
                recognizer.cancel();
            } catch (RuntimeException ignored) {
            }
        }
        recognitionActive = false;
    }

    private void finishPhoneSpeech() {
        handler.post(() -> {
            speakingReply = false;
            scheduleRestart(550);
        });
    }

    private void pollForFridayReply() {
        if (phoneToken.isEmpty()) {
            return;
        }
        long until = System.currentTimeMillis() + 6500;
        while (System.currentTimeMillis() < until) {
            try {
                Thread.sleep(450);
                JSONObject status = getJson("api/status?token=" + java.net.URLEncoder.encode(phoneToken, "UTF-8"));
                JSONObject reply = status.optJSONObject("friday_reply");
                if (reply == null) {
                    continue;
                }
                int replyId = reply.optInt("id", 0);
                String text = reply.optString("text", "");
                if (replyId > 0 && replyId != lastReplyId && !text.trim().isEmpty()) {
                    lastReplyId = replyId;
                    log("\u041f\u044f\u0442\u043d\u0438\u0446\u0430: " + text);
                    speakOnPhone(text);
                    return;
                }
            } catch (Exception ignored) {
                return;
            }
        }
    }

    private void rememberCurrentFridayReply() {
        if (phoneToken.isEmpty()) {
            return;
        }
        try {
            JSONObject status = getJson("api/status?token=" + java.net.URLEncoder.encode(phoneToken, "UTF-8"));
            JSONObject reply = status.optJSONObject("friday_reply");
            if (reply != null) {
                lastReplyId = Math.max(lastReplyId, reply.optInt("id", 0));
            }
        } catch (Exception ignored) {
        }
    }

    private boolean pairWithRelay() {
        try {
            String authToken = readAuthToken();
            if (authToken.isEmpty()) {
                log("\u041d\u0443\u0436\u043d\u043e \u0432\u043e\u0439\u0442\u0438 \u0432 \u0430\u043a\u043a\u0430\u0443\u043d\u0442 \u0432 \u043f\u0443\u043b\u044c\u0442\u0435.");
                return false;
            }
            JSONObject payload = new JSONObject();
            payload.put("code", "online");
            JSONObject response = postJson("api/pair", payload);
            if (!response.optBoolean("ok", false)) {
                log("\u041f\u0430\u0440\u0438\u043d\u0433 \u043d\u0435 \u043f\u0440\u043e\u0448\u0451\u043b: " + response.optString("error", response.toString()));
                return false;
            }
            phoneToken = response.optString("token", "");
            log("\u0421\u0435\u0441\u0441\u0438\u044f VPS \u043f\u043e\u043b\u0443\u0447\u0435\u043d\u0430.");
            return !phoneToken.isEmpty();
        } catch (Exception exc) {
            log("\u041e\u0448\u0438\u0431\u043a\u0430 VPS: " + exc.getMessage());
            phoneToken = "";
            return false;
        }
    }

    private JSONObject postJson(String path, JSONObject payload) throws Exception {
        try {
            return postJsonOnce(path, payload);
        } catch (Exception first) {
            log("\u0421\u0435\u0442\u044c \u0441\u0431\u0440\u043e\u0441\u0438\u043b\u0430 \u0437\u0430\u043f\u0440\u043e\u0441, \u043f\u043e\u0432\u0442\u043e\u0440\u044f\u044e...");
            Thread.sleep(250);
            return postJsonOnce(path, payload);
        }
    }

    private JSONObject getJson(String path) throws Exception {
        URL url = new URL(REMOTE_URL + path);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("GET");
            connection.setConnectTimeout(5000);
            connection.setReadTimeout(5000);
            connection.setUseCaches(false);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "Holy-Hub-Remote-Android-Service");
            addAuthHeader(connection);
            int code = connection.getResponseCode();
            InputStream input = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
            String body = readAll(input);
            JSONObject response = body.isEmpty() ? new JSONObject() : new JSONObject(body);
            response.put("_http_code", code);
            return response;
        } finally {
            connection.disconnect();
        }
    }

    private JSONObject postJsonOnce(String path, JSONObject payload) throws Exception {
        URL url = new URL(REMOTE_URL + path);
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        try {
            connection.setRequestMethod("POST");
            connection.setConnectTimeout(7000);
            connection.setReadTimeout(7000);
            connection.setUseCaches(false);
            connection.setDoInput(true);
            connection.setDoOutput(true);
            connection.setRequestProperty("Connection", "close");
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "application/json");
            connection.setRequestProperty("User-Agent", "Holy-Hub-Remote-Android-Service");
            addAuthHeader(connection);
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
            response.put("_http_code", code);
            return response;
        } finally {
            connection.disconnect();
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

    private String readAuthToken() {
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        return prefs.getString(PREF_AUTH_TOKEN, "");
    }

    private void addAuthHeader(HttpURLConnection connection) {
        String authToken = readAuthToken();
        if (!authToken.isEmpty()) {
            connection.setRequestProperty("Authorization", "Bearer " + authToken);
        }
    }

    private String speechErrorName(int error) {
        switch (error) {
            case SpeechRecognizer.ERROR_AUDIO:
                return "audio";
            case SpeechRecognizer.ERROR_CLIENT:
                return "client";
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                return "no microphone permission";
            case SpeechRecognizer.ERROR_NETWORK:
                return "network";
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
                return "network timeout";
            case SpeechRecognizer.ERROR_NO_MATCH:
                return "no speech match";
            case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:
                return "recognizer busy";
            case SpeechRecognizer.ERROR_SERVER:
                return "server";
            case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                return "speech timeout";
            default:
                return String.valueOf(error);
        }
    }

    private void log(String line) {
        Intent intent = new Intent(ACTION_LOG);
        intent.setPackage(getPackageName());
        intent.putExtra(EXTRA_LOG, line);
        sendBroadcast(intent);
    }

    @Override
    public void onDestroy() {
        listening = false;
        speakingReply = false;
        handler.removeCallbacks(restartRecognition);
        if (recognizer != null) {
            recognizer.destroy();
            recognizer = null;
        }
        if (tts != null) {
            tts.stop();
            tts.shutdown();
            tts = null;
        }
        super.onDestroy();
    }
}
