package com.example.starter

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView

/**
 * Kotlin starter: uses the XML layout in res/layout/activity_main.xml, so R.*
 * and resource linking are exercised. Build with:
 *   python C:/dev/android/tools/apkbuild.py <this project>
 */
class MainActivity : Activity() {

    private var count = 0

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        setContentView(R.layout.activity_main)

        val input = findViewById<EditText>(R.id.input)
        val button = findViewById<Button>(R.id.add)
        val list = findViewById<TextView>(R.id.counter)

        button.setOnClickListener {
            val text = input.text.toString().trim()
            if (text.isNotEmpty()) {
                count++
                list.text = getString(R.string.counter, count) + " — " + text
                input.setText("")
            }
        }
    }
}
