# Signal Processing Simulator

![Language](https://img.shields.io/badge/language-Python-blue)
![Python](https://img.shields.io/badge/python-3.12%2B-informational)
![Dependencies](https://img.shields.io/badge/dependencies-NumPy%20%7C%20SciPy%20%7C%20Matplotlib-013243?logo=numpy)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest)
![License](https://img.shields.io/badge/license-GPL--3.0-green)

This project lets an experimenter design and pre-plan a simulated analog-to-digital signal path. Using the classes in this repo, you can generate a PMT signal and run it through cables, splitters, amplifiers, discriminators and a digitizer. The ```CircuitAnalyzer``` class measures the signal at each stage and reports how much amplitude, area and timing is lost along the way.

## Getting Started

1. **Clone the repository:**
   ```bash
   git clone https://github.com/AverageAtBest000/SignalSimV2
   cd SignalSimV2
   ```

2. **Set up a virtual environment (Recommended):**

   Python's built-in ```venv``` module is used. On Debian/Ubuntu it ships separately; if ```python3 -m venv``` fails there, run:

   ```bash
   sudo apt update
   sudo apt install python3-venv
   ```
   Then, to create and activate a virtual environment, run:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **To run the example circuit:**
   ```bash
   python3 demo/ExampleCircuit.py
   ```
   The example simulates a typical PMT readout chain:

   ```
   PMT ──20 m RG-58──▶ Amplifier (x10) ──▶ Splitter ─┬─ 1 m ──▶ Leading-edge + constant-fraction discriminators
                                                      └─ 5 m RG-59 (wrong cable) ──▶ Terminator ──▶ Digitizer
   ```

   It prints a stage-by-stage table of gain, delay, rise time and noise, the reflections on the mismatched cable, and each event's timing from both discriminators. It then plots the signal along the chain, the time walk of the leading-edge discriminator next to the constant-fraction discriminator, and the digitized waveform with its cable echo. The settings at the top of the file (events, cables, gain, thresholds, digitizer) are meant to be changed. Pass ```--save out.png``` to save the plots instead of opening a window.

   ![Results of the detailed example circuit](demo/ExampleCircuitResults.png)
5. **To run the tests:**
   ```bash
   pip install -r development_requirements.txt
   pytest
   ```

## Project Layout

```
ComponentClasses/
├── sources/         SignalGenerator.py
├── interconnect/    Cable.py, Connector.py, Splitter.py, Terminators.py
├── electronics/     Amplifier.py, LeadingEdgeDiscriminator.py, ConstantFractionDiscriminator.py, Digitizer.py
└── analysis/        CircuitAnalyzer.py
demo/                ExampleCircuit.py and a picture of its results
tests/               one test file per component, plus a whole-chain test
```

The folders follow the signal: it starts at a **source**, travels through passive **interconnect** (cables, splitters, connectors, terminators), is processed by active **electronics**, and is measured by **analysis** tools. Every class can still be imported straight from the package, wherever its file lives:

```python
from ComponentClasses import Generator, Cable, Amplifier, Digitizer
```

## Class Overviews

| File | Class | Code Summary | Impact |
|------|-------|--------------|--------|
| ```sources/SignalGenerator``` | ```Generator``` | Creates a synthetic PMT signal (a single event or a train of events) | This is the simulated signal |
| ```interconnect/Cable``` | ```Cable``` | Simulates a coaxial cable with customizable length, velocity factor, loss and impedance | Delays the signal, reduces its amplitude in proportion to the cable's length (more at high frequencies), and adds reflections when the ends are mismatched |
| ```interconnect/Splitter``` | ```Splitter``` | Simulates a resistive splitter that divides one input signal into two | Reduces the signal's amplitude depending on the resistor values. Does not change the timing/shape |
| ```interconnect/Connector``` | ```Connector``` | Calculates how much voltage is lost when a source is plugged into a load (a voltage divider) | Reduces the amplitude; a badly mismatched load can flatten the pulse |
| ```interconnect/Terminators``` | ```Terminator``` | Represents a terminating resistor and controls how much of a signal bounces back down a cable | May add reflections to the waveform |
| ```electronics/Amplifier``` | ```Amplifier``` | Increases the amplitude of a signal by a given gain, with optional noise, filtering, saturation and slew-rate limits | Increases signal amplitude and may affect how fast the signal rises |
| ```electronics/LeadingEdgeDiscriminator``` | ```EdgeDiscriminator``` | Finds the moments an input signal goes above (and back below) a threshold | Causes timing walk because it triggers at different moments depending on signal size/noise level, and discards amplitude information |
| ```electronics/ConstantFractionDiscriminator``` | ```ConstantFractionDiscriminator``` | Finds the moment a pulse reaches a fixed fraction of its own height | Gives timing that does not depend on pulse amplitude, and discards amplitude information |
| ```electronics/Digitizer``` | ```Digitizer``` | Takes in an analog signal and returns a digitized waveform | Discretizes the time and voltage of a signal, and may clip it |
| ```analysis/CircuitAnalyzer``` | ```CircuitAnalyzer``` | Records the signal at each stage and measures peak, area, rise/fall time, delay and reflections | Does not change the signal; reports losses between stages |
| ```__init__``` | | Each folder's ```__init__.py``` imports its classes, and the top-level one imports them all, so they can be used with ```from ComponentClasses import ...``` | |

Classes were used in the development of the project in order to increase code maintainability.

## How to Use

Every component works on a pair of NumPy arrays: an evenly spaced ```time_array``` (in seconds) and a ```voltage_array``` of the same length. Components hand signals to each other as *open-circuit (Thévenin) voltages* together with a source impedance, and the next component applies its own load. A typical chain looks like this (see ```demo/ExampleCircuit.py``` for a full example):

```python
import numpy as np
from ComponentClasses import Generator, Splitter, Connector, Digitizer, CircuitAnalyzer

time_array = np.linspace(0, 100e-9, 5000)

generator = Generator()                      # 50 ohm output impedance
voltage_array = generator.get_PMT_signal(expected_photoelectrons=40, time_array=time_array,
                                         t_0=10e-9, Tau_fall=2.1e-9, Tau_rise=0.9e-9,
                                         Tau_fall_spe=6e-9, Tau_rise_spe=2e-9, polarity=1)

splitter = Splitter(16.5, 16.5, 16.5)
_, signal_a, impedance_a, signal_b, impedance_b = splitter.split(
    time_array, voltage_array, load_1_impedance=50, load_2_impedance=50,
    source_impedance=generator.output_impedance)

digitizer = Digitizer()                      # 50 ohm input impedance
_, loaded_voltage = Connector.connect(time_array, signal_b, impedance_b, digitizer.input_impedance)

digitized_time, adc_codes, reconstructed_voltage, was_clipped = digitizer.digitize(
    time_array=time_array, loaded_voltage_array=loaded_voltage,
    sampling_rate_Hz=2e9, num_bits=12, min_volts=-1.0, max_volts=1.0)
```

Record each stage with ```CircuitAnalyzer.record_stage()``` and call ```get_report()``` to see the measurements.

## ```sources/SignalGenerator.py```

The ```SignalGenerator.py``` file contains the ```Generator``` class. Its method ```get_PMT_signal()``` returns a synthetic signal that is modeled after a photo-multiplier tube signal. To do this, we used a double exponential, initially represented as:

$$
    f(t) = e^{ \frac{-(t - t_0)}{ \tau_f} } - e^{ \frac{-(t - t_0)}{ \tau_r} }
$$

The generator was later modified to use the normalized function:

$$
    f(t) =  \frac {e^{ \frac{-(t - t_0)}{ \tau_f} } - e^{ \frac{-(t - t_0)}{ \tau_r} }} { \tau_f - \tau_r}
$$

When $\tau_f = \tau_r = \tau$ this is $0/0$, so the limit is used instead:

$$
    f(t) = \frac{t - t_0}{\tau^2} e^{ \frac{-(t - t_0)}{\tau} }
$$

Implemented in code as:

```Python
def normalized_double_exponential(cls, time_array, t_0, Tau_fall, Tau_rise):
    time_array = np.asarray(time_array, dtype=float)
    # Clamp to zero before t_0: avoids exp overflow there, and those samples are zeroed anyway.
    elapsed = np.maximum(time_array - t_0, 0.0)

    if np.isclose(Tau_fall, Tau_rise, rtol=1e-9, atol=0):
        raw_wave = elapsed / Tau_fall**2 * np.exp(-elapsed / Tau_fall)
    else:
        raw_wave = ( np.exp( -elapsed / Tau_fall) - np.exp( -elapsed / Tau_rise )  ) / (Tau_fall - Tau_rise)

    return np.where(time_array >= t_0, raw_wave, 0)
```
where ```np.where(time_array >= t_0, raw_wave, 0)``` prevents the pulse from existing before the event begins.


```get_arrival_rate()``` multiplies the normalized double exponential by ```mean_number_photoelectrons```:

$$
    \lambda(t) = N_{expected}f(t)
$$

Where $\lambda$ outputs a measurement in photo-electrons per second. Because $f(t)$ integrates to one:

$$
    \int  \lambda(t) \ dt = N_{expected}
$$

*Function for arrival rate calculation*
```python
def get_arrival_rate(cls, mean_number_photoelectrons, scintillator_double_exponential ):
        return mean_number_photoelectrons * scintillator_double_exponential
```

In ```get_PMT_signal()```, we then calculate the time delta between each time step, ```dt```. Multiplying the result of ```get_arrival_rate()``` by ```dt``` yields an array ```expected```, where ```expected[i]``` gives you the number of photo-electrons that are expected to arrive during time bin ```i```.


The ```expected``` array is then used to draw from a Poisson distribution in order to calculate the actual number of photo-electron arrivals at each time bin.

```Python
        photoelectron_arrivals = rng.poisson(lam=expected, size=len(expected))
```


A for loop is then used to sum the signal produced by each photo-electron using ```get_photoelectron_voltage()```. Each photo-electron is placed at a uniformly random time inside its bin, plus a Gaussian transit-time jitter whose FWHM is ```transit_time_spread_fwhm``` (0 by default). The parameters used are: ```polarity```, ```SPE_pulse_area```, ```relative_gain```, and ```double_exponential_SPE```. Where:

* ```SPE_pulse_area``` represents the area under the pulse generated by a photo-electron. This can either be passed in directly using ```pulse_area_method = "direct"``` and passing in the desired ```SPE_pulse_area``` (default ```8.0e-12``` V·s), or estimated using ```pulse_area_method = "estimate_from_g_r"``` and passing in ```terminator_resistance``` and ```PMT_gain``` ($A = R\,e\,G$).

* **The pulse area is converted to an open-circuit value by default.** Unless ```SPE_pulse_area_is_open_circuit=True```, the area is assumed to have been measured across ```measurement_impedance``` (50 Ω by default, or ```terminator_resistance``` when estimating from gain) and is scaled by $\frac{Z_{out} + Z_{meas}}{Z_{meas}}$. With the default 50 Ω generator and 50 Ω measurement, this doubles the area, so that the pulse returns to its measured size once a 50 Ω load is applied.

* ```relative_gain``` is drawn from a normal distribution with a mean of one and a deviation of ```relative_gain_sigma```, passed in by the user. Negative draws are clipped to zero.

* ```double_exponential_SPE``` is passed in using the ```normalized_double_exponential``` function with ```Tau_fall``` and ```Tau_rise``` set using their respective SPE values and ```t_0``` set to the time when the photo-electron arrived.

### Event trains

```get_PMT_event_train()``` calls ```get_PMT_signal()``` once for each entry of ```event_times``` and sums the results. ```Tau_fall```, ```Tau_rise```, ```Tau_fall_spe``` and ```Tau_rise_spe``` may each be a single value shared by every event, or an array with one value per event. ```random_seeds``` may be ```None```, a single integer (expanded into one independent seed per event), or one seed per event.

```get_gaussian_signal()``` returns a plain Gaussian pulse, which is useful as a simple test signal.


## ```interconnect/Splitter.py```
The ```Splitter.py``` file contains the ```Splitter``` class. The ```Splitter``` class contains method ```split()```, which returns ```(time_array, open_circuit_output_1, output_impedance_1, open_circuit_output_2, output_impedance_2)```: an open-circuit voltage array for each branch, along with the impedance seen looking back into that branch, so that the load can be applied later. To do this, we first calculate the impedance of the source branch:

$$
    Z_{SourceBranch} = Z_{SourceImpedance} + R_1
$$

We can do the same for the remaining branches:

$$
    Z_{Branch1} = Z_{Load1} + R_2
$$

$$
    Z_{Branch2} = Z_{Load2} + R_3
$$

To follow our convention of returning open-circuit Thévenin signals, each output is calculated with its own load removed. With load 1 disconnected, no current flows through $R_2$, so the open-circuit voltage at output 1 is the voltage across branch 2:

$$
    V_{out1}(t) = V_{in}(t) \frac{Z_{Branch2}}{Z_{SourceBranch} + Z_{Branch2}} \qquad V_{out2}(t) = V_{in}(t) \frac{Z_{Branch1}}{Z_{SourceBranch} + Z_{Branch1}}
$$

The impedance seen by each load is:

$$
    Z_{out1} = R_2 + Z_{SourceBranch}||Z_{Branch2}
$$

$$
    Z_{out2} = R_3 + Z_{SourceBranch}||Z_{Branch1}
$$



## ```interconnect/Cable.py```
The ```Cable.py``` file contains the ```Cable``` class. The ```Cable``` class contains method ```propagation()```, which takes in an unloaded, open circuit voltage array and returns the voltage seen across the load at the far end of the cable. Delay, frequency-dependent loss, reflections at both ends and an optional impedance discontinuity are taken into account. ```time_array``` must be evenly spaced.

The one-way delay is:

$$
    t_d = \frac{L_m}{V_f c}
$$

where $L_m$ is cable length in meters, $V_f$ is the cable's velocity factor, and $c$ is the speed of light. The reflection coefficients at the load and at the source are:

$$
    \Gamma_L = \frac{Z_L - Z_0}{Z_L + Z_0} \qquad \Gamma_S = \frac{Z_S - Z_0}{Z_S + Z_0}
$$

The source and the cable form a voltage divider, so the wave launched into the cable is:

$$
    V_{pulse}(t) = V_{in}(t) - V_{baseline} \qquad V_{launch}(t) = V_{pulse}(t)\frac{Z_0}{Z_S + Z_0}
$$

**Loss.** ```attenuation_db_per_m``` is the loss at ```attenuation_reference_frequency``` $f_{ref}$, and the loss scales with $\sqrt{f}$ (skin effect). Over a distance $d$ the cable applies the causal skin-effect transfer function

$$
    H_d(f) = \exp\left(-a_d (1 + j) \sqrt{f / f_{ref}}\right), \qquad a_d = \frac{\ln 10}{20}\,\alpha\, d
$$

whose magnitude is the requested $\sqrt{f}$ loss and whose phase keeps the response causal (no signal before the pulse arrives). It is applied with a zero-padded FFT so the end of the pulse does not wrap around to the start of the record. ```get_attenuation()``` returns the flat (frequency-independent) factor $A = 10^{-\alpha L_m / 20}$ for reference only.

**Reflections.** Writing $h_d$ for the impulse response of $H_d$, the voltage change at the load is the sum of the first arrival and each echo, every echo losing signal over a further $2L_m$ of cable:

$$
   \Delta V_{load}(t) = (1 + \Gamma_L)\sum_{n = 0}^{N-1} (\Gamma_L\Gamma_S)^n \left(h_{(2n+1)L_m} * V_{launch}\right)(t - (2n+1)t_d)
$$

where $N$ is ```max_round_trips```. The sum stops early once an echo would arrive after the end of the record, or its peak falls below ```minimum_reflection_voltage```.

**Discontinuity.** If ```discontinuity_impedance``` and ```discontinuity_distance_m``` ($x$) are given, with $\Gamma_D = \frac{Z_D - Z_0}{Z_D + Z_0}$, one extra echo (reflected at the discontinuity, then at the source, then travelling to the load) is added:

$$
    (1 + \Gamma_L)\,\Gamma_D \Gamma_S \left(h_{L_m + 2x} * V_{launch}\right)\left(t - \frac{L_m + 2x}{V_f c}\right)
$$

**Baseline.** The DC baseline settles to the resistive divider between source and load:

$$
    V_{out}(t) = V_{baseline}\frac{Z_L}{Z_S + Z_L} + \Delta V_{load}(t)
$$

## ```interconnect/Terminators.py```
The ```Terminators.py``` file contains the ```Terminator``` class, which stores a termination impedance. ```get_ref_coefficient()``` returns its reflection coefficient against a cable's characteristic impedance (1 for an open circuit):

$$
    \Gamma = \frac{Z_{term} - Z_0}{Z_{term} + Z_0}
$$

```apply_reflection()``` runs a signal through a ```Cable``` with the terminator as the load, using ```Cable.propagation()``` described above.

## ```interconnect/Connector.py```
The ```Connector.py``` file contains the ```Connector``` class. The ```Connector``` class contains method ```connect()```, which takes in an unloaded, open circuit voltage array and returns a signal loaded with the load impedance. Reflections and attenuation are not taken into account. As a result, this class simply acts as a voltage divider:

$$
   V_{loaded}(t) = V_{in}(t) \frac{ Z_{load} }{ Z_{load} + Z_{source} }
$$

## ```electronics/Amplifier.py```
The ```Amplifier.py``` file contains the ```Amplifier``` class. The ```Amplifier``` class contains method ```amplify()```, which takes in a loaded voltage array and returns an open circuit Thévenin voltage signal. To do this, we first remove the baseline and apply the gain passed in by the user:

$$
   V_{pulse}(t) = V_{in}(t) - V_{baseline}
$$

$$
   V_{amplified}(t) = A_v V_{pulse}(t)
$$

Where $A_v$ is the voltage gain. Gain may either be given as a unit-less quantity or in units of decibels. If gain is given in decibels, it is converted into a linear, unit-less multiplier.

The full processing order is:

1. ```input_noise_rms``` (Gaussian, seeded by ```random_seed```) is added before the gain.
2. The gain is applied.
3. The optional high-pass (```low_cutoff_freq```) and low-pass (```high_cutoff_freq```) filters are applied.
4. ```output_noise_rms``` is added.
5. ```output_baseline``` is added and the output is limited to ```[min_voltage_out, max_voltage_out]```. By default the limit is a hard clip, so the gain is exact anywhere between the rails; pass ```saturation_knee``` (between 0 and 1) to stay linear up to that fraction of the headroom and then roll off smoothly into the rail. Infinite rails mean no limit.
6. Finally, the slew-rate limits are applied.

## ```electronics/LeadingEdgeDiscriminator.py```
The ```LeadingEdgeDiscriminator.py``` file contains the ```EdgeDiscriminator``` class. Its method ```apply()``` takes in a voltage array and returns ```(lead_indices, lead_times, trail_indices, trail_times)```.

A **leading edge** is recorded the first time the signal reaches ```threshold``` while the discriminator is not triggered. The discriminator then stays triggered until the signal falls back past the threshold by ```hysteresis``` volts (10% of $|threshold|$ by default; pass 0 to disable). This stops noise on an edge from producing a burst of triggers. The **trailing edge** is reported at the last threshold crossing before the signal fell past that release level, so the pulse width is still measured at the threshold.

For negative pulses, pass ```polarity = -1``` and a negative ```threshold```. Crossing times are found by linear interpolation between the two samples on either side of the threshold:

$$
    t_{cross} = t_{i-1} + \frac{V_{threshold} - V_{i-1}}{V_i - V_{i-1}}\left(t_i - t_{i-1}\right)
$$

Because the threshold is fixed, a large pulse crosses it earlier on its rising edge than a small pulse with the same start time. This amplitude-dependent shift is called *time walk*.

## ```electronics/ConstantFractionDiscriminator.py```
The ```ConstantFractionDiscriminator.py``` file contains the ```ConstantFractionDiscriminator``` class. The ```ConstantFractionDiscriminator``` class contains method ```apply()```, which takes in a loaded voltage array and returns ```(crossing_indexes, crossing_times)```. We start the process by removing the signal baseline:

$$
   V_{pulse}(t) = V_{in}(t) - V_{baseline}
$$

With $V_{pulse}(t)$, we derive two other signals for use in analysis: an inverted, attenuated copy (scaled by the fraction $f$, ```attenuation```) and a delayed copy (delayed by $t_{delay}$, ```delay```, and zero before the start of the record). Their sum is:

$$
   V_{CFD}(t) = V_{pulse}(t - t_{delay}) - f\,V_{pulse}(t)
$$

$V_{CFD}$ crosses zero when the delayed pulse equals $f$ times the current pulse. For pulses of the same shape, this happens at the same point on the pulse regardless of its amplitude, which removes the time walk of a leading-edge discriminator.

To ignore noise, the discriminator only *arms* while $V_{pulse}$ is past ```armed_threshold``` (in the direction given by ```polarity```). While armed, a zero crossing of $V_{CFD}$ (negative to positive for ```polarity = 1```, positive to negative for ```polarity = -1```) is recorded, with its time found by linear interpolation. After a crossing, the discriminator waits until $V_{pulse}$ falls back below the arming threshold before it can fire again. If the pulse drops below the arming threshold without a zero crossing, the discriminator disarms.

## ```electronics/Digitizer.py```
The ```Digitizer.py``` file contains the ```Digitizer``` class, which stores the digitizer's ```input_impedance``` (50 Ω by default). Its method ```digitize()``` takes in a loaded voltage array and returns ```(discrete_times, ADC_codes, reconstructed_voltage, was_clipped)```.

1. **Sampling.** Samples are taken every $1/f_s$ seconds (```sampling_rate_Hz```), starting ```sample_phase``` seconds after the first time in ```time_array```. A real digitizer's clock is not locked to the event, so ```sample_phase = "random"``` draws a uniformly random phase (seeded by ```random_seed```). The voltage at each sample time is linearly interpolated from the input, and ```dc_offset``` is added.
2. **Clipping.** Samples outside ```[min_volts, max_volts]``` are clipped, and ```was_clipped``` marks which ones were.
3. **Quantization.** With $N$ = ```num_bits```, the voltage range is split into $2^N$ levels:

$$
    \text{LSB} = \frac{V_{max} - V_{min}}{2^N} \qquad \text{code} = \left\lfloor \frac{V - V_{min}}{\text{LSB}} \right\rfloor
$$

The codes are limited to $[0, 2^N - 1]$. Each code is converted back to the voltage at the middle of its level:

$$
    V_{reconstructed} = V_{min} + \left(\text{code} + \tfrac{1}{2}\right)\text{LSB}
$$

Triggering (```event_threshold```, ```polarity```, ```pre_trigger_time```, ```post_trigger_time```) is not implemented yet; passing any of these raises an error.

## ```analysis/CircuitAnalyzer.py```
The ```CircuitAnalyzer.py``` file contains the ```CircuitAnalyzer``` class, which records the signal at each stage of the chain and measures how it changes.

* ```record_stage()``` stores a stage's waveform and measures it: baseline (given, the mean over ```baseline_window```, or the median of the record), baseline RMS, peak time and amplitude, pulse area, rise and fall times (between ```low_fraction``` and ```high_fraction``` of the peak, 10% and 90% by default), FWHM and signal-to-noise ratio. A record may contain several pulses (for example an event train); each is measured, and the top-level values describe the largest one. If ```characteristic_impedance``` and ```load_impedance``` are given, it also reports the reflection coefficients, reflected power fraction, return loss and VSWR. If ```adc_codes``` or ```was_clipped``` are given, it reports the ADC code range and the number and fraction of clipped samples.
* ```display_diagnostics()``` prints the measurements for one stage.
* ```compare_stages()``` compares two stages: delay (by cross-correlation, or between peaks with ```delay_method="peak"```), peak ratio, change in dB, signal loss percentage, pulse area change, baseline shift, changes in rise time, fall time and FWHM, and shape correlation.
* ```get_report()``` returns every stage's measurements. Pass ```reference_stage_name``` to also compare every other stage against that one.
