package io.github.khavishauckaloo.stegtexthider;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/** The format of core.py and the check of scan.py, so phone and computer open each other's messages. */
public final class Stego {
    private static final String ALPHABET = "\u2061\u2062\u2063\u2064";
    private static final byte[] MAGIC = {'S', 'H', 2};
    private static final int SALT = 16, NONCE = 12, ITERATIONS = 600000, V1_ITERATIONS = 390000;
    private static final int MAX_MESSAGE = 5 * 1024 * 1024;

    /** A problem the person can be told about as it is. */
    public static final class Problem extends Exception {
        Problem(String text) { super(text); }
    }

    public static String encode(String cover, String message, String password) throws Problem {
        if (message.isEmpty()) throw new Problem("message must not be empty.");
        if (password.isEmpty()) throw new Problem("password must not be empty.");
        for (int i = 0; i < cover.length(); i++) {
            if (ALPHABET.indexOf(cover.charAt(i)) >= 0) {
                throw new Problem("The normal text already contains hidden characters. Remove them first.");
            }
        }
        byte[] salt = random(SALT), nonce = random(NONCE);
        byte[] sealed;
        try {
            Cipher cipher = cipher(Cipher.ENCRYPT_MODE, password, salt, nonce, ITERATIONS);
            cipher.updateAAD(MAGIC);
            sealed = cipher.doFinal(compress(message.getBytes(StandardCharsets.UTF_8)));
        } catch (GeneralSecurityException e) {
            throw new Problem("This phone could not encrypt the message.");
        }
        ByteArrayOutputStream payload = new ByteArrayOutputStream();
        for (byte[] part : new byte[][] {MAGIC, salt, nonce, sealed}) payload.write(part, 0, part.length);
        StringBuilder symbols = new StringBuilder();
        for (byte b : payload.toByteArray()) {
            for (int shift = 6; shift >= 0; shift -= 2) symbols.append(ALPHABET.charAt((b >> shift) & 3));
        }
        return hide(cover, symbols.toString());
    }

    public static String decode(String text, String password) throws Problem {
        byte[] data = extractV2(text);
        int iterations = ITERATIONS;
        boolean old = data == null;
        if (old) {
            data = extractV1(text);
            iterations = V1_ITERATIONS;
        }
        if (data == null) throw new Problem("No hidden data found in the provided text.");
        if (data.length < SALT + NONCE + 16) throw new Problem("Hidden payload is too short or damaged to decrypt.");
        try {
            byte[] salt = java.util.Arrays.copyOfRange(data, 0, SALT);
            byte[] nonce = java.util.Arrays.copyOfRange(data, SALT, SALT + NONCE);
            Cipher cipher = cipher(Cipher.DECRYPT_MODE, password, salt, nonce, iterations);
            if (!old) cipher.updateAAD(MAGIC);
            byte[] packed = cipher.doFinal(data, SALT + NONCE, data.length - SALT - NONCE);
            return new String(decompress(packed), StandardCharsets.UTF_8);
        } catch (GeneralSecurityException | DataFormatException e) {
            throw new Problem("Decryption failed: wrong password, or the text was changed or damaged.");
        }
    }

    public static boolean hasHiddenData(String text) {
        return extractV2(text) != null || extractV1(text) != null;
    }

    /** How many suspicious invisible characters the text holds. */
    public static int invisibleCount(String text) {
        int[] points = text.codePoints().toArray();
        int count = 0;
        for (int i = 0; i < points.length; i++) {
            if (suspicious(points[i]) && !normalUse(points, i)) count++;
        }
        return count;
    }

    private static boolean tag(int c) { return c >= 0xE0000 && c < 0xE0080; }

    private static boolean suspicious(int c) {
        return c == 0x00AD || c == 0x180E || c == 0x200B || c == 0x200C || c == 0x200D || c == 0xFEFF
                || (c >= 0x2060 && c <= 0x2064) || c == 0x061C || c == 0x200E || c == 0x200F
                || (c >= 0x202A && c <= 0x202E) || (c >= 0x2066 && c <= 0x206F) || tag(c);
    }

    private static boolean normalUse(int[] t, int i) {
        int c = t[i];
        if (c == 0xFEFF) return i == 0;
        if (c == 0x200C || c == 0x200D) {
            if (i == 0 || i + 1 >= t.length) return false;
            return t[i - 1] > 127 && !suspicious(t[i - 1]) && t[i + 1] > 127 && !suspicious(t[i + 1]);
        }
        if (tag(c)) {
            int j = i - 1;
            while (j >= 0 && tag(t[j])) j--;
            int k = i;
            while (k < t.length && tag(t[k]) && t[k] != 0xE007F) k++;
            return j >= 0 && t[j] == 0x1F3F4 && k < t.length && t[k] == 0xE007F && k - j <= 8;
        }
        return false;
    }

    private static String hide(String cover, String symbols) {
        int[] points = cover.codePoints().toArray();
        List<Integer> places = new ArrayList<>();
        for (int i = 0; i + 1 < points.length; i++) {
            if (points[i] != ' ' && points[i] != '\n') continue;
            int kind = Character.getType(points[i + 1]);
            if (kind != Character.NON_SPACING_MARK && kind != Character.COMBINING_SPACING_MARK
                    && kind != Character.ENCLOSING_MARK) places.add(i + 1);
        }
        if (places.isEmpty()) return cover + symbols;
        int size = (symbols.length() + places.size() - 1) / places.size();
        StringBuilder out = new StringBuilder();
        int last = 0;
        for (int n = 0; n < places.size(); n++) {
            int place = places.get(n);
            out.append(new String(points, last, place - last));
            int from = Math.min(n * size, symbols.length()), to = Math.min(from + size, symbols.length());
            out.append(symbols, from, to);
            last = place;
        }
        return out.append(new String(points, last, points.length - last)).toString();
    }

    private static byte[] extractV2(String text) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int held = 0, count = 0;
        for (int i = 0; i < text.length(); i++) {
            int value = ALPHABET.indexOf(text.charAt(i));
            if (value < 0) continue;
            held = (held << 2) | value;
            if (++count == 4) {
                out.write(held);
                held = count = 0;
            }
        }
        byte[] data = out.toByteArray();
        if (data.length < MAGIC.length || data[0] != 'S' || data[1] != 'H' || data[2] != 2) return null;
        return java.util.Arrays.copyOfRange(data, MAGIC.length, data.length);
    }

    private static byte[] extractV1(String text) {
        StringBuilder seq = new StringBuilder();
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '\u200c' || c == '\u2060' || c == '\u200d' || c == '\u2062') seq.append(c);
        }
        int end = seq.indexOf("\u200d\u2062");
        if (end < 8) return null;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (int i = 0; i + 8 <= end; i += 8) {
            int b = 0;
            for (int k = i; k < i + 8; k++) b = (b << 1) | (seq.charAt(k) == '\u2060' ? 1 : 0);
            out.write(b);
        }
        return out.toByteArray();
    }

    private static Cipher cipher(int mode, String password, byte[] salt, byte[] nonce, int iterations)
            throws GeneralSecurityException {
        byte[] key = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                .generateSecret(new PBEKeySpec(password.toCharArray(), salt, iterations, 256)).getEncoded();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
        return cipher;
    }

    private static byte[] random(int size) {
        byte[] bytes = new byte[size];
        new SecureRandom().nextBytes(bytes);
        return bytes;
    }

    private static byte[] compress(byte[] data) {
        Deflater deflater = new Deflater(9);
        deflater.setInput(data);
        deflater.finish();
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        while (!deflater.finished()) out.write(buffer, 0, deflater.deflate(buffer));
        deflater.end();
        return out.toByteArray();
    }

    private static byte[] decompress(byte[] data) throws DataFormatException {
        Inflater inflater = new Inflater();
        inflater.setInput(data);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        while (!inflater.finished()) {
            int n = inflater.inflate(buffer);
            if (n == 0 && !inflater.finished()) throw new DataFormatException("cut short");
            out.write(buffer, 0, n);
            if (out.size() > MAX_MESSAGE) throw new DataFormatException("too large");
        }
        inflater.end();
        return out.toByteArray();
    }
}
