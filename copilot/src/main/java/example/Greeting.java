package example;

public final class Greeting {
    private Greeting() {}

    public static String to(String name) {
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(to(args.length > 0 ? args[0] : "world"));
    }
}
