package com.audiowav.smash_pad

import android.content.pm.PackageManager
import android.os.Build
import android.view.WindowManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var networkResult: MethodChannel.Result? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val preferences = getSharedPreferences("smash_pad", MODE_PRIVATE)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "smash_pad/device")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "loadSettings" -> result.success(mapOf(
                        "host" to preferences.getString("host", ""),
                        "token" to preferences.getString("token", "")
                    ))
                    "saveSettings" -> {
                        preferences.edit()
                            .putString("host", call.argument<String>("host"))
                            .putString("token", call.argument<String>("token"))
                            .apply()
                        result.success(null)
                    }
                    "requestLocalNetwork" -> {
                        val permission = "android.permission.ACCESS_LOCAL_NETWORK"
                        if (Build.VERSION.SDK_INT >= 37 && applicationInfo.targetSdkVersion >= 37 &&
                            checkSelfPermission(permission) != PackageManager.PERMISSION_GRANTED) {
                            if (networkResult != null) {
                                result.success(false)
                            } else {
                                networkResult = result
                                requestPermissions(arrayOf(permission), 8765)
                            }
                        } else result.success(true)
                    }
                    else -> result.notImplemented()
                }
            }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 8765) {
            networkResult?.success(grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED)
            networkResult = null
        }
    }
}
