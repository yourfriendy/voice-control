# R8 rules. Classes named in AndroidManifest.xml are kept automatically.
-dontwarn org.bouncycastle.**
-dontwarn org.conscrypt.**
-dontwarn org.openjsse.**
# Keep line numbers so crash reports from the session log stay readable.
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
