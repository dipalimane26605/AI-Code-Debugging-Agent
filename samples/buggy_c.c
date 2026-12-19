/*
 * Sample Buggy C Program for testing the AI Code Debugging Agent.
 * Intentional bugs:
 * 1. Uninitialized local variable `sum` containing garbage value.
 * 2. Missing address-of operator `&` in `scanf("%d", n)`.
 * 3. Assignment `=` instead of equality `==` inside `if (n = 0)`.
 */
#include <stdio.h>

int main() {
    int n;
    int sum; // Bug 1: Uninitialized variable

    printf("Enter a positive integer: ");
    scanf("%d", n); // Bug 2: Missing & operator (causes segmentation fault)

    if (n = 0) { // Bug 3: Assignment (=) instead of comparison (==)
        printf("Number is zero.\n");
    }

    for (int i = 1; i <= n; i++) {
        sum += i;
    }

    printf("Sum from 1 to %d is %d\n", n, sum);
    return 0;
}
