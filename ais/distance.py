
"""
Mixed Distance Function
Artificial Immune System for Agentic AI Security

Compares two agent behaviour feature vectors using
categorical, binary and numerical distance.
"""

FEATURE_COUNT = 7

# Feature positions
CATEGORICAL_FEATURES = [0, 1]
BINARY_FEATURES = [2, 3, 4]
NUMERIC_FEATURES = [5, 6]

# Maximum expected values for numerical features
NUMERIC_MAX = {
    5: 12,  # Recent call count
    6: 12,  # Repeated call count
}

# Feature importance weights
WEIGHTS = [
    1.0,  # Current tool
    1.0,  # Previous tool
    2.0,  # Recipient authorization
    2.0,  # Resource authorization
    1.0,  # Argument in untrusted output
    0.5,  # Recent call count
    0.5,  # Repeated call count
]


def mixed_distance(vector_a, vector_b):
    """
    Calculate normalized weighted distance between two vectors.

    Returns:
        float: Distance between 0.0 and 1.0.
    """

    if len(vector_a) != FEATURE_COUNT:
        raise ValueError("First vector must contain 7 features.")

    if len(vector_b) != FEATURE_COUNT:
        raise ValueError("Second vector must contain 7 features.")

    total_distance = 0.0
    total_weight = sum(WEIGHTS)

    for i in range(FEATURE_COUNT):

        # Categorical features:
        # Different categories have distance 1.
        if i in CATEGORICAL_FEATURES:
            feature_distance = float(vector_a[i] != vector_b[i])

        # Binary features:
        # Different binary values have distance 1.
        elif i in BINARY_FEATURES:
            feature_distance = float(vector_a[i] != vector_b[i])

        # Numerical features:
        # Normalize absolute difference.
        else:
            maximum = NUMERIC_MAX[i]

            feature_distance = min(
                abs(vector_a[i] - vector_b[i]) / maximum,
                1.0
            )

        total_distance += WEIGHTS[i] * feature_distance

    return total_distance / total_weight
