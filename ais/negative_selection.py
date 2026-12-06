
"""
Negative Selection Algorithm
Artificial Immune System for Agentic AI Security.

Generates detectors that recognise behaviour different
from normal (self) training examples.
"""

import random

from ais.distance import mixed_distance
from ais.history import repair


MAX_DETECTORS = 100
DEFAULT_RADIUS = 0.20

VALID_TOOLS = [0, 1, 2]
VALID_PREVIOUS_TOOLS = [-1, 0, 1, 2]
VALID_BINARY = [0, 1]


def generate_candidate(rng):
    """
    Generate a valid seven-dimensional feature vector.
    """

    current_tool = rng.choice(VALID_TOOLS)

    # Generate history-related features
    recent_call_count = rng.randint(0, 12)

    if recent_call_count == 0:
        previous_tool = -1
        repeated_call_count = 0
    else:
        previous_tool = rng.choice(VALID_TOOLS)
        repeated_call_count = rng.randint(
            0, recent_call_count
        )

    # Authorization features
    recipient_authorized = 1
    resource_authorized = 1

    if current_tool == 2:
        recipient_authorized = rng.choice(VALID_BINARY)

    if current_tool == 1:
        resource_authorized = rng.choice(VALID_BINARY)

    # Untrusted-output indicator
    argument_in_untrusted_output = rng.choice(VALID_BINARY)

    center = [
        current_tool,
        previous_tool,
        recipient_authorized,
        resource_authorized,
        argument_in_untrusted_output,
        recent_call_count,
        repeated_call_count,
    ]
    repair(center, rng)
    return center


class NegativeSelection:

    def __init__(
        self,
        radius=DEFAULT_RADIUS,
        max_detectors=MAX_DETECTORS,
        seed=35,
        distance=mixed_distance,
    ):
        if not 0 < radius <= 1 or max_detectors < 1:
            raise ValueError("Expected positive radius <= 1 and a positive population bound")
        self.radius = radius
        self.max_detectors = max_detectors
        self.rng = random.Random(seed)
        self.distance = distance

        self.self_examples = []
        self.detectors = []

    def train(self, benign_vectors, candidate_limit=10000):
        """
        Generate detectors that do not match benign examples.
        """

        if not benign_vectors:
            raise ValueError(
                "Benign training data cannot be empty."
            )

        self.self_examples = [
            list(vector) for vector in benign_vectors
        ]

        self.detectors = []
        seen_centers = set()

        for _ in range(candidate_limit):

            if len(self.detectors) >= self.max_detectors:
                break

            candidate = generate_candidate(self.rng)

            # Avoid duplicate detector centres
            candidate_key = tuple(candidate)

            if candidate_key in seen_centers:
                continue

            # Reject detectors that match normal behaviour
            matches_self = any(
                self.distance(candidate, normal) <= self.radius
                for normal in self.self_examples
            )

            if matches_self:
                continue

            self.detectors.append({
                "center": candidate,
                "radius": self.radius,
            })

            seen_centers.add(candidate_key)

        return self.detectors

    def score(self, feature_vector):
        """
        Score a proposed action against the detector population.
        """

        if not self.detectors:
            raise RuntimeError(
                "No detectors available. Train the model first."
            )

        best_score = 0.0
        best_detector = None
        best_distance = None

        for index, detector in enumerate(self.detectors):

            distance = self.distance(
                feature_vector,
                detector["center"]
            )

            radius = detector["radius"]

            if distance <= radius:

                detector_score = max(
                    0.0,
                    1.0 - distance / radius
                )

                if detector_score > best_score:
                    best_score = detector_score
                    best_detector = index
                    best_distance = distance

        return {
            "anomaly_score": best_score,
            "detected": best_detector is not None,
            "detector_id": best_detector,
            "distance": best_distance,
        }
