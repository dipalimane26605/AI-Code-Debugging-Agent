/**
 * Sample Buggy Java Program for testing the AI Code Debugging Agent.
 * Intentional bugs:
 * 1. Loop condition `i <= numbers.length` causes ArrayIndexOutOfBoundsException.
 * 2. String comparison using `==` instead of `.equals()`.
 * 3. Integer division truncating decimal average.
 */
public class BuggyJava {
    public static void main(String[] args) {
        int[] numbers = {10, 20, 30, 40, 50};
        int sum = 0;

        // Bug 1: Off-by-one error (<= instead of <)
        for (int i = 0; i <= numbers.length; i++) {
            sum += numbers[i];
        }

        // Bug 2: Integer division loses fractional precision
        double average = sum / numbers.length;
        System.out.println("Average: " + average);

        String status = new String("PASS");
        // Bug 3: Comparing Strings with == instead of .equals()
        if (status == "PASS") {
            System.out.println("Student passed!");
        }
    }
}
