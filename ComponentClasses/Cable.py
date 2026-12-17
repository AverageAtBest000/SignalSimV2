import numpy as np
import scipy.constants as constants
import scipy.signal as signal
class Cable:
    
    def __init__(   self,
                    length_m: float,
                    velocity_factor: float,
                    attenuation_db_per_m: float,
                    characteristic_impedance: float = 50.0,
                    attenuation_reference_frequency: float = 100e6,
                    discontinuity_impedance: float = None,
                    discontinuity_distance_m: float = None
                    ):
        
        """
        Store the Cable's physical characteristics 
        Args:
            length_m (float): The length of the cable in meters.
            velocity_factor (float): The cable's velocity factor.
            attenuation_db_per_m (float): Attenuation per meter of the cable in decibels. 
            characteristic_impedance (float): 
        """

        self.validate_constructor_params(characteristic_impedance, length_m, velocity_factor, attenuation_db_per_m)
        self.characteristic_impedance = characteristic_impedance
        self.length_m = length_m
        self.velocity_factor = velocity_factor
        self.attenuation_db_per_m = attenuation_db_per_m
        self.attenuation_reference_frequency = attenuation_reference_frequency
        self.discontinuity_impedance = discontinuity_impedance
        self.discontinuity_distance_m = discontinuity_distance_m        



    def validate_constructor_params(self, characteristic_impedance, length_m, velocity_factor, attenuation_db_per_m):
        if not np.isfinite(characteristic_impedance) or characteristic_impedance <= 0:
            raise ValueError("characteristic_impedance must be finite and greater than zero")
        if not np.isfinite(length_m) or length_m < 0:
            raise ValueError("length_m must be finite and not negative")
        if not np.isfinite(velocity_factor) or not 0 < velocity_factor <= 1:
            raise ValueError("velocity_factor must be greater than zero and 1 >= ")
        if not np.isfinite(attenuation_db_per_m) or attenuation_db_per_m < 0:
            raise ValueError("attenuation_db_per_m must be finite and not negative")


    def propagation(self,
                    time_array: np.ndarray,
                    open_circuit_voltage_array: np.ndarray,
                    source_impedance: float,
                    load_impedance: float,
                    signal_baseline: float,
                    max_round_trips: int,
                    minimum_reflection_voltage: float = 0.0
                    ) ->  tuple[np.ndarray, np.ndarray ] :
            
        """
        Calculate and return the effect on a given signal after it has traveled through a cable.

        Args:
            time_array (np.ndarray): Array of time values in seconds.
            open_circuit_voltage_array (np.ndarray): Corresponding open circuit voltage values of the incoming signal at each time bin in time_array.
            source_impedance (float): impedance of the component inputing the signal
            load_impedance (float): impedance of the load component 
            signal_baseline (float): Signal baseline. May be 0.0 or a DC offset 
            max_round_trips (int): the maximum amount of times a signal can travel from its source, down the cable, and back.
            minimum_reflection_voltage (float): Stop adding reflections when the largest magnitude of the next incident wave is below this voltage.
        Returns:
            time_array (np.ndarray): Original time array.
            loaded_output_voltage (np.ndarray): Voltage seen at the far end of the cable with the load applied
        """

        self.validate_method_params(
            time_array,
            open_circuit_voltage_array,
            source_impedance,
            load_impedance,
            signal_baseline,
            max_round_trips
        )

        pulse_voltage = open_circuit_voltage_array - signal_baseline
        delay = self.calculate_delay()

        load_reflection = self.get_reflection_coefficient(load_impedance)

        source_reflection = self.get_reflection_coefficient(source_impedance)

        launch_factor = self.characteristic_impedance / (source_impedance + self.characteristic_impedance)


        launched_wave  = pulse_voltage * launch_factor

        current_incident_wave = self.apply_frequency_dependent_attenuation( time_array = time_array, voltage_array = launched_wave, distance_m = self.length_m )

        current_arrival_delay = delay

        output_voltage_change = np.zeros(len(open_circuit_voltage_array))
        
        for round_trip in range(max_round_trips):
            
            if current_arrival_delay > time_array[-1] - time_array[0] or (round_trip > 0 and np.max(np.abs(current_incident_wave)) < minimum_reflection_voltage):
                break
            
            delayed_incident_wave = self.delay_wave(
                                                    time_array,
                                                    voltage_array = current_incident_wave,  
                                                    delay = current_arrival_delay
                                                    )
            
            load_contribution = delayed_incident_wave * (1 + load_reflection)

            output_voltage_change = output_voltage_change + load_contribution

            # The echo reflects off the load, travels back to the source, reflects again and
            # travels back to the load: it loses signal over 2 * length on every round trip.
            current_incident_wave = self.apply_frequency_dependent_attenuation(
                                                    time_array = time_array,
                                                    voltage_array = current_incident_wave * load_reflection * source_reflection,
                                                    distance_m = 2 * self.length_m
                                                    )

            current_arrival_delay = current_arrival_delay + (2 * delay)

        if self.discontinuity_impedance is not None and self.discontinuity_distance_m is not None:
            output_voltage_change = output_voltage_change + self.get_discontinuity_contribution( time_array = time_array, launched_wave = launched_wave, source_reflection = source_reflection, load_reflection = load_reflection )

        # The DC baseline settles to the ordinary resistive divider between source and load.
        loaded_baseline = signal_baseline * self.get_dc_load_factor(source_impedance, load_impedance)

        loaded_output_voltage = loaded_baseline + output_voltage_change

        return time_array, loaded_output_voltage

    @classmethod
    def get_dc_load_factor(cls, source_impedance, load_impedance):

        if np.isinf(load_impedance):
            return 1.0

        return load_impedance / (source_impedance + load_impedance)

    def validate_method_params(self, time_array, voltage_array, source_impedance, load_impedance, signal_baseline, max_round_trips):

        if time_array.ndim != 1 or voltage_array.ndim != 1:
            raise ValueError("time_array and voltage_array must be in 1D")
        if len(time_array) != len(voltage_array) or len(time_array) < 2:
            raise ValueError("time_array and voltage_array must be equal in length and contain at least two samples")
        if not np.all(np.isfinite(time_array)) or not np.all(np.isfinite(voltage_array)):
            raise ValueError("time_array and voltage_array must not contain infinite values")
        time_steps = np.diff(time_array)
        if np.any(time_steps <= 0):
            raise ValueError("time_array must be increasing")
        if not np.allclose(time_steps, time_steps[0], rtol=1e-6, atol=0):
            raise ValueError("time_array must be evenly spaced")
        if not np.isfinite(signal_baseline):
            raise ValueError("signal_baseline must be finite")
        if max_round_trips <= 0 or type(max_round_trips) is not int:
            raise ValueError("max_round_trips must be a positive integer")

    def calculate_delay(self):

        propagation_speed = self.velocity_factor * constants.speed_of_light
        delay = self.length_m / propagation_speed

        return delay

    def get_reflection_coefficient(self, impedance):

        if np.isinf(impedance):
            return 1.0

        reflection_coefficient  = (impedance - self.characteristic_impedance) / (impedance + self.characteristic_impedance)

        return reflection_coefficient

    def get_attenuation(self):
        
        loss = self.attenuation_db_per_m * self.length_m
        atten_factor = 10 ** (- loss / 20)
        
        return atten_factor


    def delay_wave(self, time_array, voltage_array, delay):

        new_time_array = time_array - delay
        delayed_wave = np.interp( x = new_time_array, xp = time_array, fp = voltage_array, left = 0, right = 0)

        return delayed_wave

    def apply_frequency_dependent_attenuation( self, time_array, voltage_array, distance_m ):
        """
        Apply skin-effect loss that scales with sqrt(frequency) and equals attenuation_db_per_m
        at attenuation_reference_frequency.

        The transfer function is the causal skin-effect response
            H(f) = exp(-a * (1 + j) * sqrt(f / f_ref)),   a = loss_dB(f_ref) * ln(10) / 20,
        i.e. exp(-k * sqrt(s)). Its magnitude is the requested sqrt(f) loss and its phase is the
        matching minimum phase, so no signal appears before the input does. The record is
        zero-padded so the tail of the pulse does not wrap around to the start.
        """

        attenuation_db_at_reference = self.attenuation_db_per_m * distance_m

        if attenuation_db_at_reference == 0:
            return np.asarray(voltage_array, dtype=float).copy()

        num_samples = len(voltage_array)
        time_delta = time_array[1] - time_array[0]

        padded_length = 1 << int(np.ceil(np.log2(4 * num_samples)))

        frequencies = np.fft.rfftfreq(padded_length, d=time_delta)
        voltage_spectrum = np.fft.rfft(voltage_array, n=padded_length)

        attenuation_nepers = attenuation_db_at_reference * np.log(10) / 20
        frequency_ratio = np.sqrt(frequencies / self.attenuation_reference_frequency)

        transfer_function = np.exp(-attenuation_nepers * (1 + 1j) * frequency_ratio)

        attenuated_voltage = np.fft.irfft( voltage_spectrum * transfer_function, n=padded_length )

        return attenuated_voltage[:num_samples]
    

    def get_discontinuity_contribution( self, time_array, launched_wave, source_reflection, load_reflection ):
        discontinuity_reflection =  ( self.discontinuity_impedance - self.characteristic_impedance) / ( self.discontinuity_impedance + self.characteristic_impedance)

        propagation_speed = self.velocity_factor * constants.speed_of_light

        # Path: source -> discontinuity -> back to source -> reflect -> all the way to the load.
        echo_distance =  self.length_m + 2 * self.discontinuity_distance_m

        echo_delay =  echo_distance / propagation_speed
        
        echo_wave =  launched_wave * discontinuity_reflection * source_reflection 

        echo_wave = self.apply_frequency_dependent_attenuation( time_array=time_array, voltage_array=echo_wave, distance_m=echo_distance )

        delayed_echo = self.delay_wave( time_array=time_array, voltage_array=echo_wave, delay=echo_delay )

        return delayed_echo * (1 + load_reflection)
