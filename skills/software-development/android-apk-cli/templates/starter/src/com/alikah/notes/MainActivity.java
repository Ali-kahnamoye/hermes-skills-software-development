package com.alikah.notes;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;

public class MainActivity extends Activity {

    private static final String PREFS = "notes";
    private static final String KEY = "items";

    private final ArrayList<String> notes = new ArrayList<>();
    private ArrayAdapter<String> adapter;
    private EditText input;
    private TextView counter;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_main);

        input = findViewById(R.id.input);
        counter = findViewById(R.id.counter);
        Button add = findViewById(R.id.add);
        ListView list = findViewById(R.id.list);

        load();

        adapter = new ArrayAdapter<>(this, R.layout.item_note, R.id.note_text, notes);
        list.setAdapter(adapter);

        add.setOnClickListener(v -> addNote());

        list.setOnItemLongClickListener((parent, view, pos, id) -> {
            confirmDelete(pos);
            return true;
        });

        refreshCounter();
    }

    private void addNote() {
        String text = input.getText().toString().trim();
        if (text.isEmpty()) {
            Toast.makeText(this, R.string.hint_note, Toast.LENGTH_SHORT).show();
            return;
        }
        notes.add(0, text);
        adapter.notifyDataSetChanged();
        input.setText("");
        save();
        refreshCounter();
        hideKeyboard();
    }

    private void confirmDelete(int pos) {
        new AlertDialog.Builder(this)
                .setMessage(notes.get(pos))
                .setPositiveButton("حذف", (d, w) -> {
                    notes.remove(pos);
                    adapter.notifyDataSetChanged();
                    save();
                    refreshCounter();
                })
                .setNegativeButton("انصراف", null)
                .show();
    }

    private void refreshCounter() {
        counter.setText(notes.isEmpty()
                ? getString(R.string.empty)
                : getString(R.string.counter, notes.size()));
    }

    private void hideKeyboard() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        View v = getCurrentFocus();
        if (imm != null && v != null) imm.hideSoftInputFromWindow(v.getWindowToken(), 0);
    }

    private void load() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        String raw = sp.getString(KEY, "[]");
        try {
            JSONArray arr = new JSONArray(raw);
            for (int i = 0; i < arr.length(); i++) notes.add(arr.getString(i));
        } catch (JSONException ignored) {
            // corrupt store: start clean rather than crash
        }
    }

    private void save() {
        JSONArray arr = new JSONArray();
        for (String n : notes) arr.put(n);
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY, arr.toString()).apply();
    }
}
