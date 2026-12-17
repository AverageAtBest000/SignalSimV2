import string

import numpy as np
import scipy.constants as constants
from typing_extensions import deprecated

class Generator: 
    
    


    def __init__(self, output_impedance = 50.0):
        self.output_impedance = output_impedance

    """============ Methods for simulation of PMT signal with scintillator=============="""
    
    
    @classmethod
    @deprecated("use normalized_double_exponential(), get_arival_rate() instead")
    def get_double_exponential(cls, num_photoelectrons, T, t_0, Tau_fall, Tau_rise):
        return num_photoelectrons * cls.normalized_double_exponential(T, t_0, Tau_fall, Tau_rise)
    
    @classmethod
    def normalized_double_exponential(cls, time_array, t_0, Tau_fall, Tau_rise): 
        """
        Unit-area pulse (exp(-t/Tau_fall) - exp(-t/Tau_rise)) / (Tau_fall - Tau_rise), zero before t_0.

        When Tau_fall == Tau_rise this is 0/0; the limit is the unit-area pulse t/Tau^2 * exp(-t/Tau).
        """
        time_array = np.asarray(time_array, dtype=float)
        # Clamp to zero before t_0: avoids exp overflow there, and those samples are zeroed anyway.
        elapsed = np.maximum(time_array - t_0, 0.0)

        if np.isclose(Tau_fall, Tau_rise, rtol=1e-9, atol=0):
            raw_wave = elapsed / Tau_fall**2 * np.exp(-elapsed / Tau_fall)
        else:
            raw_wave = ( np.exp( -elapsed / Tau_fall) - np.exp( -elapsed / Tau_rise )  ) / (Tau_fall - Tau_rise)

        return np.where(time_array >= t_0, raw_wave, 0)

    @classmethod
    def get_arrival_rate(cls, mean_number_photoelectrons, scintillator_double_exponential ):
        return mean_number_photoelectrons * scintillator_double_exponential
                
    @classmethod
    def get_arrival_rate_peak(cls, peak_voltage, scintillator_double_exponential):
        
        max = np.max(scintillator_double_exponential)
        max_normalized_exponential = scintillator_double_exponential / max

        return peak_voltage * max_normalized_exponential

    @classmethod
    def get_photoelectron_voltage(cls, polarity, SPE_pulse_area, relative_gain, double_exponential_SPE):
        return polarity * SPE_pulse_area * relative_gain * double_exponential_SPE 

    @classmethod
    def set_pulse_area(cls, method, SPE_pulse_area = None, PMT_gain = None, termination_resistance = None) -> float:
        
        if method.lower() == "direct" and SPE_pulse_area is not None:
                return SPE_pulse_area
        elif method.lower() == "estimate_from_g_r" and PMT_gain is not None and termination_resistance is not None:
            return termination_resistance * constants.elementary_charge * PMT_gain 
        else:
            raise ValueError("unknown method or incorrect arguments detected")


    def convert_to_open_circuit_pulse_area(self, measured_pulse_area, measurement_impedance):
        return measured_pulse_area * ( (self.output_impedance + measurement_impedance) / measurement_impedance)


    def get_PMT_signal( 
        self, 
        expected_photoelectrons: int, 
        time_array: np.ndarray, 
        t_0: float, 
        Tau_fall: float, 
        Tau_rise: float, 
        Tau_fall_spe: float, 
        Tau_rise_spe: float, 
        polarity: int, 
        SPE_pulse_area: float = 8.0e-12, 
        relative_gain_sigma: float = 0.2,
        transit_time_spread_fwhm = 0.0,
        random_seed: int = None,
        pulse_area_method: str = "direct",
        terminator_resistance: float = None,
        PMT_gain: float = None,
        SPE_pulse_area_is_open_circuit: bool = False,
        measurement_impedance: float = None
    ) -> np.ndarray:


     
        """
        Apply the load of a component the to the open circut voltage of the preceding component 
        
        Args:
            expected_photoelectrons (int): mean number of photoelectrons expected to reach the photocathode 
            time_array (np.ndarray): Array of signal's time values in seconds.
            t_0 (float): Time at which the pulse begins 
            Tau_fall (float): Constant that controls the decay time of the scintillator double exponential. A larger value will make the signal take longer to decay.
            Tau_rise (float): Constant that controls the rise time of the scintillator double exponential. A larger value will make the signal take longer to reach its peak. 
            Tau_fall_spe (float): Constant that controls the decay time of the double exponential of a single photoelectron. A larger value will make the signal take longer to decay.
            Tau_rise_spe (float): Constant that controls the rise time of the double exponential of a single photoelectron. A larger value will make the signal take longer to reach its peak.
            polarity (int): Polarity of the signal (1 or -1)
            SPE_pulse_area (float): The area under the curve of a single photo-electron pulse 
            relative_gain_sigma (float): Standard deviation of photoelctron signal intensity.
            transit_time_spread_fwhm (float): Variation in time it takes photoelectrons to reach the anode of the PMT after entering the tube. 
            random_seed (int): Seed used to generate samples from probability spreads (posson and uniform)
            pulse_area_method (str): Method for calculating pulse area under a photo-electron signal. May be "direct" or "estimate_from_g_r, which estimates using the PMT's gain and termination resistance"
            terminator_resistance (float): Optional parameter descrinbing the resistance of the resistor used to estimate the SPE pulse area
            PMT_gain (float): Optional parameter used if pulse area is estimated instead of passed in directly 
            SPE_pulse_area_is_open_circuit (bool): Optional parameter  
            measurement_impedance
        Return:
            time_array (np.ndarray): original time array.
            loaded_voltage_array (np.ndarray): Array of voltage values after the load has been applied

        """
    

        num_samples = len(time_array)
        dt = time_array[1] - time_array[0]
        
        signal = np.zeros(num_samples)

        rng = np.random.default_rng(random_seed)

        TTS_standard_dev = transit_time_spread_fwhm / 2.355
        
        expected = self.get_arrival_rate(expected_photoelectrons, self.normalized_double_exponential(time_array, t_0, 
                                                                                                   Tau_fall, Tau_rise))
        expected = np.clip(expected, 0, None) * dt
        photoelectron_arrivals = rng.poisson(lam=expected, size=len(expected))
        
        pulse_area = self.set_pulse_area(method = pulse_area_method, SPE_pulse_area = SPE_pulse_area, termination_resistance = terminator_resistance, PMT_gain = PMT_gain)        
        

        if not SPE_pulse_area_is_open_circuit:
           
           if measurement_impedance is None:
               
               if pulse_area_method.lower() == "estimate_from_g_r":
                   measurement_impedance = terminator_resistance
               else:
                   measurement_impedance = 50.0
           
           pulse_area = self.convert_to_open_circuit_pulse_area( measured_pulse_area=pulse_area, measurement_impedance=measurement_impedance)


        for i in range(len(photoelectron_arrivals)):
            
            for photoelectron in range(photoelectron_arrivals[i]):

                relative_gain = np.clip(rng.normal(1.0, relative_gain_sigma), 0, a_max=None)
                
                gaussian_offset = 0 if transit_time_spread_fwhm < 0 else rng.normal(0, TTS_standard_dev) 
                # expected[i] counts arrivals anywhere in [t_i, t_i + dt), so place the
                # photoelectron uniformly inside its bin instead of at the bin's start.
                in_bin_offset = rng.uniform(0, dt)
                photoelectron_time = time_array[i] + in_bin_offset + gaussian_offset

                contribution = self.get_photoelectron_voltage(
                    polarity = polarity,
                    SPE_pulse_area = pulse_area,
                    relative_gain = relative_gain,
                    double_exponential_SPE = ( self.normalized_double_exponential(
                                                    time_array=time_array,
                                                    t_0=photoelectron_time,
                                                    Tau_fall=Tau_fall_spe,
                                                    Tau_rise=Tau_rise_spe
                                                    )
                    )
                )

                signal += contribution 

        return signal


    def get_PMT_event_train( self, time_array : np.ndarray, 
                             event_times: np.ndarray , 
                             expected_photoelectrons: int, 
                             polarity: int,
                             Tau_fall,
                             Tau_rise,
                             Tau_fall_spe,
                             Tau_rise_spe,
                             random_seeds = None,
                             pulse_area_method : str = "direct",
                             terminator_resistance: float = None,
                             PMT_gain: float = None,
                             SPE_pulse_area_is_open_circuit: bool = False,
                             measurement_impedance: float = None
                            ) -> np.ndarray:
        
        """
        Sum one PMT pulse per entry of event_times.

        Tau_fall, Tau_rise, Tau_fall_spe and Tau_rise_spe may each be a scalar (shared by every
        event) or an array with one value per event. random_seeds may be None (unseeded), a single
        int (expanded into one independent seed per event), or one seed per event.
        """
        event_times = np.atleast_1d(np.asarray(event_times, dtype=float))
        num_events = len(event_times)

        def per_event(name, values):
            values = np.asarray(values)
            if values.ndim == 0:
                return [values.item()] * num_events
            if len(values) != num_events:
                raise ValueError(f"{name} must be a scalar or have one entry per event ({num_events}), got {len(values)}")
            return list(values)

        Tau_fall = per_event("Tau_fall", Tau_fall)
        Tau_rise = per_event("Tau_rise", Tau_rise)
        Tau_fall_spe = per_event("Tau_fall_spe", Tau_fall_spe)
        Tau_rise_spe = per_event("Tau_rise_spe", Tau_rise_spe)

        if random_seeds is None:
            random_seeds = [None] * num_events
        elif np.ndim(random_seeds) == 0:
            random_seeds = [int(seed) for seed in np.random.SeedSequence(int(random_seeds)).generate_state(num_events)]
        else:
            random_seeds = per_event("random_seeds", random_seeds)

        waveform = np.zeros(len(time_array))

        count = 0
        for event_time in event_times:

            current_wave = self.get_PMT_signal( expected_photoelectrons = expected_photoelectrons,
                                                time_array = time_array, 
                                                t_0 = event_time,
                                                polarity = polarity,
                                                Tau_fall = Tau_fall[count],
                                                Tau_rise = Tau_rise[count],
                                                Tau_fall_spe = Tau_fall_spe[count] ,
                                                Tau_rise_spe = Tau_rise_spe[count],
                                                random_seed = random_seeds[count],
                                                pulse_area_method = pulse_area_method,
                                                terminator_resistance = terminator_resistance,
                                                PMT_gain = PMT_gain,
                                                SPE_pulse_area_is_open_circuit = SPE_pulse_area_is_open_circuit,
                                                measurement_impedance = measurement_impedance
                                                 )
            count += 1 
            waveform += current_wave
    
        return waveform
        
    """============ Methods for simulation of PMT signal with scintillator=============="""

    def get_gaussian_signal(self, time_array, max_amplitude, standard_deviation, center_time = None):
        """
        Gaussian pulse of height max_amplitude centered on center_time
        (the middle of time_array when center_time is None).
        """
        time_array = np.asarray(time_array, dtype=float)

        if center_time is None:
            center_time = (time_array[0] + time_array[-1]) / 2

        return max_amplitude * np.exp( -((time_array - center_time) ** 2) / (2 * standard_deviation ** 2) )
