import io.github.khavishauckaloo.stegtexthider.Stego;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/** Lets check.py call Stego: each argument after the command is Base64 UTF-8. */
public class Cli {
    public static void main(String[] args) throws Exception {
        String[] a = new String[args.length];
        for (int i = 1; i < args.length; i++) a[i] = new String(Base64.getDecoder().decode(args[i]), StandardCharsets.UTF_8);
        String out;
        try {
            if (args[0].equals("encode")) out = Stego.encode(a[1], a[2], a[3]);
            else if (args[0].equals("decode")) out = Stego.decode(a[1], a[2]);
            else out = Stego.hasHiddenData(a[1]) + " " + Stego.invisibleCount(a[1]);
        } catch (Stego.Problem e) {
            out = "PROBLEM " + e.getMessage();
        }
        System.out.print(Base64.getEncoder().encodeToString(out.getBytes(StandardCharsets.UTF_8)));
    }
}
