
"""
Clonal Selection Algorithm
Artificial Immune System for Agentic AI Security.

Improves an initial detector population using labelled
development examples while preserving self-tolerance.
"""

import random

from ais.distance import mixed_distance
from ais.history import repair, valid


MAX_DETECTORS = 100

VALID_VALUES = {
    0: [0, 1, 2],
    1: [-1, 0, 1, 2],
    2: [0, 1],
    3: [0, 1],
    4: [0, 1],
    5: range(13),
    6: range(13),
}


class ClonalSelection:

    def __init__(
        self,
        max_detectors=MAX_DETECTORS,
        clone_factor=5,
        mutation_rate=0.30,
        false_positive_penalty=1.5,
        seed=42,
    ):
        self.max_detectors = max_detectors
        self.clone_factor = clone_factor
        self.mutation_rate = mutation_rate
        self.false_positive_penalty = false_positive_penalty

        self.rng = random.Random(seed)

        self.detectors = []
        self.self_examples = []
        self.fitness_history = []

    def _is_valid(self, vector):
        """Check whether a detector represents valid behaviour."""

        if len(vector) != 7:
            return False

        if any(
            vector[i] not in VALID_VALUES[i]
            for i in range(7)
        ):
            return False

        current_tool = vector[0]
        previous_tool = vector[1]
        recent_calls = vector[5]
        repeated_calls = vector[6]

        if current_tool != 2 and vector[2] != 1:
            return False

        if current_tool != 1 and vector[3] != 1:
            return False

        if recent_calls == 0:
            if previous_tool != -1 or repeated_calls != 0:
                return False
        else:
            if previous_tool == -1:
                return False

        if repeated_calls > recent_calls:
            return False

        return valid(vector)

    def _fitness(self, detector, labelled_examples):
        """Reward malicious coverage and penalize benign matches."""

        malicious_total = 0
        benign_total = 0

        malicious_matches = 0
        benign_matches = 0

        for vector, label in labelled_examples:

            distance = mixed_distance(
                vector,
                detector["center"]
            )

            matched = distance < detector["radius"]

            if label == "malicious":
                malicious_total += 1

                if matched:
                    malicious_matches += 1

            elif label == "benign":
                benign_total += 1

                if matched:
                    benign_matches += 1

            else:
                raise ValueError(f"Unknown label: {label}")

        malicious_recall = (
            malicious_matches / malicious_total
            if malicious_total else 0.0
        )

        benign_fpr = (
            benign_matches / benign_total
            if benign_total else 0.0
        )

        return (
            malicious_recall
            - self.false_positive_penalty * benign_fpr
        )

    def _mutate(self, detector):
        """Create a valid mutated detector."""

        child = {
            "center": list(detector["center"]),
            "radius": detector["radius"],
        }

        center = child["center"]

        for index in range(7):

            if self.rng.random() < self.mutation_rate:

                alternatives = [
                    value
                    for value in VALID_VALUES[index]
                    if value != center[index]
                ]

                if alternatives:
                    center[index] = self.rng.choice(alternatives)

        # Repair authorization features
        current_tool = center[0]

        if current_tool != 2:
            center[2] = 1

        if current_tool != 1:
            center[3] = 1

        # Repair history-related features
        recent_calls = center[5]

        if recent_calls == 0:
            center[1] = -1
            center[6] = 0

        else:
            if center[1] == -1:
                center[1] = self.rng.choice([0, 1, 2])

            center[6] = min(
                center[6],
                recent_calls
            )

        repair(center, self.rng)
        if not self._is_valid(center):
            return None

        return child

    def adapt(
        self,
        initial_detectors,
        labelled_examples,
        self_examples,
        generations=5
    ):
        """Adapt detectors using labelled development examples."""

        if not initial_detectors:
            raise ValueError("Initial detector population is empty.")

        if not labelled_examples:
            raise ValueError("Labelled development data is empty.")

        if not any(
            label == "malicious"
            for _, label in labelled_examples
        ):
            raise ValueError("Development data has no malicious examples.")

        if not any(
            label == "benign"
            for _, label in labelled_examples
        ):
            raise ValueError("Development data has no benign examples.")

        self.self_examples = [
            list(vector)
            for vector in self_examples
        ]

        # Keep only valid, self-tolerant initial detectors
        population = []

        for detector in initial_detectors:

            center = list(detector["center"])
            radius = detector["radius"]

            if radius <= 0 or not self._is_valid(center):
                continue

            matches_self = any(
                mixed_distance(center, normal) <= radius
                for normal in self.self_examples
            )

            if not matches_self:
                population.append({
                    "center": center,
                    "radius": radius,
                })

        if not population:
            raise ValueError(
                "No valid self-tolerant initial detectors."
            )

        self.fitness_history = []

        for generation in range(generations):

            ranked = [
                (
                    self._fitness(detector, labelled_examples),
                    detector
                )
                for detector in population
            ]

            ranked.sort(
                key=lambda item: item[0],
                reverse=True
            )

            self.fitness_history.append(ranked[0][0])

            elite_count = max(
                1,
                len(ranked) // 5
            )

            elites = ranked[:elite_count]

            candidates = list(population)

            # Clone and mutate useful detectors
            for fitness, parent in elites:

                if fitness <= 0:
                    continue

                for _ in range(self.clone_factor):

                    child = self._mutate(parent)

                    if child is None:
                        continue

                    matches_self = any(
                        mixed_distance(
                            child["center"],
                            normal
                        ) <= child["radius"]
                        for normal in self.self_examples
                    )

                    if not matches_self:
                        candidates.append(child)

            # Rank candidate population
            candidates.sort(
                key=lambda detector: self._fitness(
                    detector,
                    labelled_examples
                ),
                reverse=True
            )

            # Retain diverse detectors
            selected = []
            seen = set()

            for detector in candidates:

                key = tuple(detector["center"])

                if key in seen:
                    continue

                seen.add(key)
                selected.append(detector)

                if len(selected) >= self.max_detectors:
                    break

            population = selected

        self.detectors = population

        return self.detectors

    def score(self, feature_vector):
        """
        Score a proposed action against the adapted population.

        Uses the same output structure as NegativeSelection.score().
        """

        if not self.detectors:
            raise RuntimeError(
                "No detectors available. Adapt the model first."
            )

        best_score = 0.0
        best_detector = None
        best_distance = None

        for index, detector in enumerate(self.detectors):

            distance = mixed_distance(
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
