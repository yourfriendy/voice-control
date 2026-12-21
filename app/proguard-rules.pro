# R8 rules. The app uses no reflection; libraries ship their own rules.
-dontwarn okhttp3.internal.platform.**
-dontwarn org.conscrypt.**
-dontwarn org.bouncycastle.**
-dontwarn org.openjsse.**
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
