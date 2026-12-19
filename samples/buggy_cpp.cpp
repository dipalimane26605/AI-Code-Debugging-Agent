/*
 * Sample Buggy C++ Program for testing the AI Code Debugging Agent.
 * Intentional bugs:
 * 1. Out-of-bounds access `i <= scores.size()` on `std::vector`.
 * 2. Memory leak: dynamically allocated array `new int[100]` is never freed with `delete[]`.
 * 3. Division by zero if `scores` is empty.
 */
#include <iostream>
#include <vector>

double computeAverage(const std::vector<int>& scores) {
    int* tempBuffer = new int[100]; // Bug 1: Memory leak (never deleted)
    int total = 0;

    // Bug 2: `i <= scores.size()` reads past the end of the vector
    for (size_t i = 0; i <= scores.size(); i++) {
        total += scores[i];
    }

    // Bug 3: Potential division by zero if vector is empty
    return static_cast<double>(total) / scores.size();
}

int main() {
    std::vector<int> scores = {88, 92, 79, 95};
    std::cout << "Class Average: " << computeAverage(scores) << std::endl;
    return 0;
}
