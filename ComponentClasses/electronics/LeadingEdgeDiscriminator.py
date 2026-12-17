import numpy as np

class EdgeDiscriminator:

    def __init__(self, threshold: float, polarity: int, input_impedance: float, hysteresis: float = None):
        """
        Args:
            threshold (float): trigger level in volts (negative for negative pulses).
            polarity (int): 1 for positive pulses, -1 for negative pulses.
            input_impedance (float): input impedance in ohms.
            hysteresis (float): once triggered, the signal must fall back past the threshold by this
                many volts before the discriminator can trigger again. Stops noise on an edge from
                producing a burst of triggers. Defaults to 10% of |threshold|; pass 0 to disable.
        """
        if polarity not in (1, -1):
            raise ValueError("polarity must be 1 or -1")

        if hysteresis is None:
            hysteresis = 0.1 * abs(threshold)
        if hysteresis < 0:
            raise ValueError("hysteresis must not be negative")

        self.threshold = threshold
        self.polarity = polarity
        self.input_impedance = input_impedance
        self.hysteresis = hysteresis

    def apply(self, time_array: np.ndarray, signal_array: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Return (lead_indices, lead_times, trail_indices, trail_times).

        A leading edge is the first threshold crossing while disarmed. The trailing edge is
        confirmed only once the signal is past the threshold by the hysteresis amount, and is
        reported at the last threshold crossing before that point, so the pulse width is still
        measured at the threshold.
        """
        oriented_signal = self.polarity * np.asarray(signal_array, dtype=float)
        oriented_threshold = self.polarity * self.threshold
        release_level = oriented_threshold - self.hysteresis

        lead_indices = []
        trail_indices = []

        triggered = False
        last_fall_index = None

        for index, value in enumerate(oriented_signal):

            if not triggered:
                if value >= oriented_threshold:
                    triggered = True
                    last_fall_index = None
                    lead_indices.append(index)
                continue

            if value < oriented_threshold and oriented_signal[index - 1] >= oriented_threshold:
                last_fall_index = index

            if value < release_level:
                triggered = False
                trail_indices.append(last_fall_index)

        lead_indices = np.array(lead_indices, dtype=int)
        trail_indices = np.array(trail_indices, dtype=int)

        lead_times = self.interpolate_crossing_times( time_array, signal_array, lead_indices)
        trail_times = self.interpolate_crossing_times( time_array, signal_array, trail_indices)

        return lead_indices, lead_times, trail_indices, trail_times

        
    def interpolate_crossing_times(self, time_array, signal_array, indices):

        crossing_times = []

        for index in indices:
            
            if index == 0:
                crossing_times.append(time_array[0])
            else:
                previous_index = index - 1
                voltage_change = signal_array[index] - signal_array[previous_index]
                crossing_fraction = (self.threshold - signal_array[previous_index]) / voltage_change
                crossing_time = time_array[previous_index] + crossing_fraction * ( time_array[index] - time_array[previous_index] )
                crossing_times.append(crossing_time)

        return np.array(crossing_times)
