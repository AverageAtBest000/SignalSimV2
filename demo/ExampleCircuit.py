"""
Detailed example circuit: a typical PMT readout chain.

    PMT -> 20 m RG-58 -> Amplifier (x10) -> Splitter
    Splitter output 1 -> 1 m RG-58 -> Leading-edge and constant-fraction discriminators
    Splitter output 2 -> 5 m RG-59 (wrong cable: 75 ohm) -> Terminator -> Digitizer

The PMT sits in the detector and the electronics sit in a rack, so the signal first travels
down a long cable to a fast amplifier. A resistive splitter then sends one copy to the timing
electronics (two discriminators) and the other to a digitizer that records the pulse shape.

Three events of different sizes are simulated, so the plots show the time walk of the
leading-edge discriminator and how the constant-fraction discriminator removes it.

One mistake is built in on purpose: the digitizer cable is 75 ohm RG-59 instead of 50 ohm
RG-58 (they look alike and both use BNC connectors). The mismatch at both ends of that cable
sends a small echo to the digitizer after every pulse.

Signal convention (see README):
    * Generator, Amplifier and Splitter output an OPEN-CIRCUIT voltage plus a source impedance.
    * Cable and Connector take an open-circuit voltage and return the LOADED voltage across the
      next component's input.
    * Amplifier, discriminators and Digitizer take a LOADED voltage.

Run:
    python3 demo/ExampleCircuit.py                                       # show the plots
    python3 demo/ExampleCircuit.py --save demo/ExampleCircuitResults.png  # save them instead

The script can be run from any folder.
"""

import argparse
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ComponentClasses import (
    Amplifier,
    Cable,
    CircuitAnalyzer,
    Connector,
    ConstantFractionDiscriminator,
    Digitizer,
    EdgeDiscriminator,
    Generator,
    Splitter,
    Terminator,
)


RANDOM_SEED = 7

RECORD_LENGTH_S = 400e-9
NUM_SAMPLES = 20_001

EVENTS = [
    (40e-9, 20),
    (110e-9, 60),
    (180e-9, 200),
]
POLARITY = -1

TAU_FALL, TAU_RISE = 2.1e-9, 0.9e-9
TAU_FALL_SPE, TAU_RISE_SPE = 6e-9, 2e-9
TRANSIT_TIME_SPREAD_FWHM = 0.5e-9

RG58 = dict(characteristic_impedance=50.0, velocity_factor=0.66, attenuation_db_per_m=0.15)
RG59 = dict(characteristic_impedance=75.0, velocity_factor=0.66, attenuation_db_per_m=0.11)
PMT_CABLE_LENGTH_M = 20.0
TIMING_CABLE_LENGTH_M = 1.0
DIGITIZER_CABLE_LENGTH_M = 5.0
DIGITIZER_CABLE_TYPE = RG59

AMP_GAIN = 10.0
AMP_BANDWIDTH_HZ = 300e6
AMP_INPUT_NOISE_RMS = 0.3e-3
AMP_RAILS = (-2.0, 2.0)

LED_THRESHOLD = -15e-3
CFD_FRACTION = 0.3
CFD_DELAY_S = 2.0e-9
CFD_ARM_THRESHOLD = 10e-3

DIGITIZER_RATE_HZ = 1e9
DIGITIZER_BITS = 10
DIGITIZER_RANGE = (-1.0, 0.2)

BASELINE_WINDOW = (0.0, 30e-9)


def build_signal(time_array, generator):
    seeds = np.random.SeedSequence(RANDOM_SEED).generate_state(len(EVENTS))
    pmt_open_circuit = np.zeros_like(time_array)

    for (event_time, photoelectrons), seed in zip(EVENTS, seeds):
        pmt_open_circuit += generator.get_PMT_signal(
            expected_photoelectrons=photoelectrons,
            time_array=time_array,
            t_0=event_time,
            Tau_fall=TAU_FALL,
            Tau_rise=TAU_RISE,
            Tau_fall_spe=TAU_FALL_SPE,
            Tau_rise_spe=TAU_RISE_SPE,
            polarity=POLARITY,
            transit_time_spread_fwhm=TRANSIT_TIME_SPREAD_FWHM,
            random_seed=int(seed),
        )

    return pmt_open_circuit


def run_chain():
    time_array = np.linspace(0.0, RECORD_LENGTH_S, NUM_SAMPLES)

    generator = Generator(output_impedance=50.0)
    pmt_cable = Cable(length_m=PMT_CABLE_LENGTH_M, **RG58)
    amplifier = Amplifier(
        gain=AMP_GAIN,
        gain_units="unitless",
        input_impedance=50.0,
        output_impedance=50.0,
        min_voltage_out=AMP_RAILS[0],
        max_voltage_out=AMP_RAILS[1],
        input_noise_rms=AMP_INPUT_NOISE_RMS,
        high_cutoff_freq=AMP_BANDWIDTH_HZ,
        random_seed=RANDOM_SEED,
    )
    splitter = Splitter(50 / 3, 50 / 3, 50 / 3)
    timing_cable = Cable(length_m=TIMING_CABLE_LENGTH_M, **RG58)
    digitizer_cable = Cable(length_m=DIGITIZER_CABLE_LENGTH_M, **DIGITIZER_CABLE_TYPE)
    discriminator_input_impedance = 50.0
    led = EdgeDiscriminator(threshold=LED_THRESHOLD, polarity=POLARITY,
                            input_impedance=discriminator_input_impedance)
    cfd = ConstantFractionDiscriminator(attenuation=CFD_FRACTION, delay=CFD_DELAY_S,
                                        armed_threshold=CFD_ARM_THRESHOLD,
                                        input_impedance=discriminator_input_impedance)
    digitizer = Digitizer(input_impedance=50.0)
    digitizer_termination = Terminator(impedance=digitizer.input_impedance)

    pmt_open_circuit = build_signal(time_array, generator)

    _, pmt_into_50 = Connector.connect(time_array, pmt_open_circuit,
                                       source_impedance=generator.output_impedance,
                                       load_impedance=50.0)

    _, amp_input = pmt_cable.propagation(
        time_array=time_array,
        open_circuit_voltage_array=pmt_open_circuit,
        source_impedance=generator.output_impedance,
        load_impedance=amplifier.input_impedance,
        signal_baseline=0.0,
        max_round_trips=5,
    )

    _, amp_open_circuit = amplifier.amplify(time_array, amp_input, signal_baseline=0.0)

    _, timing_open_circuit, timing_source_z, digitizer_open_circuit, digitizer_source_z = splitter.split(
        time_array,
        amp_open_circuit,
        load_1_impedance=discriminator_input_impedance,
        load_2_impedance=digitizer.input_impedance,
        source_impedance=amplifier.output_impedance,
    )

    _, discriminator_input = timing_cable.propagation(
        time_array=time_array,
        open_circuit_voltage_array=timing_open_circuit,
        source_impedance=timing_source_z,
        load_impedance=discriminator_input_impedance,
        signal_baseline=0.0,
        max_round_trips=5,
    )
    led_lead_idx, led_times, led_trail_idx, led_trail_times = led.apply(time_array, discriminator_input)
    cfd_idx, cfd_times = cfd.apply(time_array, discriminator_input, signal_baseline=0.0, polarity=POLARITY)

    _, digitizer_input = digitizer_termination.apply_reflection(
        cable=digitizer_cable,
        time_array=time_array,
        open_circuit_voltage_array=digitizer_open_circuit,
        source_impedance=digitizer_source_z,
        signal_baseline=0.0,
        max_round_trips=5,
    )
    digitized_time, adc_codes, reconstructed_voltage, was_clipped = digitizer.digitize(
        time_array=time_array,
        loaded_voltage_array=digitizer_input,
        sampling_rate_Hz=DIGITIZER_RATE_HZ,
        num_bits=DIGITIZER_BITS,
        min_volts=DIGITIZER_RANGE[0],
        max_volts=DIGITIZER_RANGE[1],
        sample_phase="random",
        random_seed=RANDOM_SEED,
    )

    analyzer = CircuitAnalyzer()
    common = dict(polarity=POLARITY, baseline_window=BASELINE_WINDOW)

    analyzer.record_stage("PMT into 50 ohm", time_array, pmt_into_50, component_name="Generator",
                          voltage_type="loaded", source_impedance=generator.output_impedance,
                          load_impedance=50.0, **common)
    analyzer.record_stage("Amplifier input", time_array, amp_input, component_name="Cable (20 m)",
                          voltage_type="loaded", source_impedance=generator.output_impedance,
                          load_impedance=amplifier.input_impedance,
                          characteristic_impedance=pmt_cable.characteristic_impedance, **common)
    analyzer.record_stage("Discriminator input", time_array, discriminator_input,
                          component_name="Cable (1 m)", voltage_type="loaded",
                          source_impedance=timing_source_z, load_impedance=discriminator_input_impedance,
                          characteristic_impedance=timing_cable.characteristic_impedance, **common)
    analyzer.record_stage("Digitizer input", time_array, digitizer_input,
                          component_name="Cable (5 m) + Terminator", voltage_type="loaded",
                          source_impedance=digitizer_source_z, load_impedance=digitizer.input_impedance,
                          characteristic_impedance=digitizer_cable.characteristic_impedance, **common)
    analyzer.record_stage("Digitized", digitized_time, reconstructed_voltage, component_name="Digitizer",
                          voltage_type="loaded", adc_codes=adc_codes, was_clipped=was_clipped, **common)

    return dict(
        time_array=time_array,
        pmt_into_50=pmt_into_50,
        amp_input=amp_input,
        amp_open_circuit=amp_open_circuit,
        discriminator_input=discriminator_input,
        digitizer_input=digitizer_input,
        digitized_time=digitized_time,
        reconstructed_voltage=reconstructed_voltage,
        adc_codes=adc_codes,
        was_clipped=was_clipped,
        led_times=led_times,
        led_trail_times=led_trail_times,
        cfd_times=cfd_times,
        timing_source_z=timing_source_z,
        timing_cable_delay=pmt_cable.calculate_delay() + timing_cable.calculate_delay(),
        digitizer_cable_delay=pmt_cable.calculate_delay() + digitizer_cable.calculate_delay(),
        digitizer_cable_round_trip=2 * digitizer_cable.calculate_delay(),
        digitizer_source_z=digitizer_source_z,
        analyzer=analyzer,
    )


def arrival_times(results):
    return np.array([event_time for event_time, _ in EVENTS]) + results["timing_cable_delay"]


def match_to_events(measured_times, arrivals, window=30e-9):
    matched = []
    for arrival in arrivals:
        candidates = measured_times[(measured_times >= arrival) & (measured_times < arrival + window)]
        matched.append(candidates[0] if len(candidates) else np.nan)
    return np.array(matched)


def format_snr(value):
    return f"{value:>8.0f}" if np.isfinite(value) else f"{'-':>8}"


def print_summary(results):
    analyzer = results["analyzer"]
    ns = 1e9

    print("=" * 82)
    print("DETAILED EXAMPLE CIRCUIT")
    print("=" * 82)
    print(f"Splitter output impedances: timing {results['timing_source_z']:.1f} ohm, "
          f"digitizer {results['digitizer_source_z']:.1f} ohm")

    print("\nStage measurements (largest pulse) and change relative to 'PMT into 50 ohm':")
    header = f"{'Stage':<22}{'Peak (mV)':>10}{'Gain':>8}{'Delay (ns)':>12}{'Rise (ns)':>11}{'FWHM (ns)':>11}{'SNR':>8}"
    print(header)
    print("-" * len(header))
    reference = "PMT into 50 ohm"
    for name, stage in analyzer.stages.items():
        m = stage["measurements"]
        if name == reference:
            gain, delay = 1.0, 0.0
        else:
            comparison = analyzer.compare_stages(reference, name)
            gain, delay = comparison["peak_amplitude_ratio"], comparison["delay_seconds"]
        print(f"{name:<22}{m['peak_amplitude_volts'] * 1e3:>10.1f}{gain:>8.2f}{delay * ns:>12.2f}"
              f"{m['rise_time_seconds'] * ns:>11.2f}{m['fwhm_seconds'] * ns:>11.2f}"
              f"{format_snr(m['signal_to_noise_ratio'])}")
    print("(SNR '-' means the stage has no noise, so its baseline RMS is zero.)")

    reflection = analyzer.stages["Digitizer input"]["reflection_information"]
    load_gamma = reflection["load_reflection_coefficient"]
    source_gamma = reflection["source_reflection_coefficient"]
    print(f"\nDigitizer cable ({DIGITIZER_CABLE_TYPE['characteristic_impedance']:.0f} ohm):")
    print(f"  reflection at the digitizer {load_gamma:+.3f}, at the splitter {source_gamma:+.3f}, "
          f"VSWR {reflection['voltage_standing_wave_ratio']:.2f}, "
          f"return loss {reflection['return_loss_db']:.1f} dB")
    print(f"  -> an echo of {load_gamma * source_gamma * 100:.1f}% of each pulse arrives "
          f"{results['digitizer_cable_round_trip'] * ns:.1f} ns after it")

    digitizer_info = analyzer.stages["Digitized"]["digitizer_information"]
    lsb = (DIGITIZER_RANGE[1] - DIGITIZER_RANGE[0]) / 2 ** DIGITIZER_BITS
    print(f"\nDigitizer: {len(results['adc_codes'])} samples, LSB {lsb * 1e3:.2f} mV, "
          f"codes {digitizer_info['minimum_adc_code']}-{digitizer_info['maximum_adc_code']}, "
          f"{digitizer_info['clipped_sample_count']} clipped samples")

    arrivals = arrival_times(results)
    led_times = match_to_events(results["led_times"], arrivals)
    cfd_times = match_to_events(results["cfd_times"], arrivals)
    time_array = results["time_array"]
    signal = results["discriminator_input"]

    print(f"\nTiming at the discriminator input, measured from when each pulse arrives "
          f"({results['timing_cable_delay'] * ns:.1f} ns of cable after the true event):")
    header = f"{'Event':>6}{'PE':>6}{'Peak (mV)':>11}{'LED (ns)':>11}{'CFD (ns)':>11}{'LED width (ns)':>16}"
    print(header)
    print("-" * len(header))
    for i, ((_, photoelectrons), arrival, led_t, cfd_t) in enumerate(zip(EVENTS, arrivals, led_times, cfd_times)):
        in_pulse = (time_array >= arrival) & (time_array < arrival + 40e-9)
        peak = np.max(POLARITY * signal[in_pulse]) * 1e3
        trail = results["led_trail_times"]
        later_trails = trail[trail > led_t] if np.isfinite(led_t) else np.array([])
        width = (later_trails[0] - led_t) * ns if len(later_trails) else np.nan
        print(f"{i + 1:>6}{photoelectrons:>6}{peak:>11.1f}{(led_t - arrival) * ns:>11.2f}"
              f"{(cfd_t - arrival) * ns:>11.2f}{width:>16.2f}")

    led_spread = np.nanmax(led_times - arrivals) - np.nanmin(led_times - arrivals)
    cfd_spread = np.nanmax(cfd_times - arrivals) - np.nanmin(cfd_times - arrivals)
    print(f"\nTime walk across events: LED {led_spread * ns:.2f} ns, CFD {cfd_spread * ns:.2f} ns")
    print("A fixed offset can be calibrated out; the spread between events of different size")
    print("(time walk) cannot. Some spread remains in the CFD from photo-electron statistics.")


def plot(results, save_path=None):
    ns = 1e9
    t = results["time_array"] * ns
    event_times = np.array([e[0] for e in EVENTS]) * ns

    fig, axes = plt.subplots(4, 1, figsize=(12, 13), sharex=False)
    fig.suptitle("Example Circuit", fontsize="x-large")

    ax = axes[0]
    ax.plot(t, results["pmt_into_50"] * 1e3, label="PMT into 50 Ω")
    ax.plot(t, results["amp_input"] * 1e3, label="Amplifier input (after 20 m)")
    ax.plot(t, results["discriminator_input"] * 1e3, label="Discriminator input (x10, split, 1 m)")
    for i, event_time in enumerate(event_times):
        ax.axvline(event_time, color="grey", linestyle=":", linewidth=1, label="Event time" if i == 0 else None)
    ax.set_title("Signal Along the Chain")
    ax.set_ylabel("Voltage (mV)")
    ax.legend(loc="lower left")

    ax = axes[1]
    window = (-2, 15)
    arrivals = arrival_times(results)
    cfd_times = match_to_events(results["cfd_times"], arrivals)
    signal = results["discriminator_input"]
    cfd_shaped = (np.interp(results["time_array"] - CFD_DELAY_S, results["time_array"], signal, left=0.0)
                  - CFD_FRACTION * signal)
    for i, ((_, photoelectrons), arrival, cfd_t) in enumerate(zip(EVENTS, arrivals, cfd_times)):
        mask = (t >= arrival * ns + window[0]) & (t <= arrival * ns + window[1])
        peak = np.max(np.abs(signal[mask]))
        line, = ax.plot(t[mask] - arrival * ns, cfd_shaped[mask] / peak,
                        label=f"Event {i + 1}: {photoelectrons} PE")
        if np.isfinite(cfd_t):
            ax.plot((cfd_t - arrival) * ns, 0, "D", color=line.get_color())
    ax.plot([], [], "D", color="grey", label="CFD fires")
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set_xlim(window)
    ax.set_title("Constant-Fraction Discriminator")
    ax.set_xlabel("Time after pulse arrival (ns)")
    ax.set_ylabel("Shaped signal / peak")
    ax.legend(loc="lower left", fontsize="small")

    ax = axes[2]
    window = (-2, 15)
    arrivals = arrival_times(results)
    led_times = match_to_events(results["led_times"], arrivals)
    cfd_times = match_to_events(results["cfd_times"], arrivals)
    for i, ((_, photoelectrons), arrival, led_t, cfd_t) in enumerate(zip(EVENTS, arrivals, led_times, cfd_times)):
        mask = (t >= arrival * ns + window[0]) & (t <= arrival * ns + window[1])
        line, = ax.plot(t[mask] - arrival * ns, results["discriminator_input"][mask] * 1e3,
                        label=f"Event {i + 1}: {photoelectrons} PE")
        if np.isfinite(led_t):
            ax.plot((led_t - arrival) * ns, LED_THRESHOLD * 1e3, "o", color=line.get_color())
        if np.isfinite(cfd_t):
            ax.axvline((cfd_t - arrival) * ns, color=line.get_color(), linestyle="-.", linewidth=1)
    ax.plot([], [], "o", color="grey", label="LED fires")
    ax.plot([], [], color="grey", linestyle="-.", linewidth=1, label="CFD fires")
    ax.axhline(LED_THRESHOLD * 1e3, color="tab:red", linestyle="--", linewidth=1, label="Threshold")
    ax.set_xlim(window)
    ax.set_title("Leading-Edge Discriminator")
    ax.set_xlabel("Time after pulse arrival (ns)")
    ax.set_ylabel("Voltage (mV)")
    ax.legend(loc="lower left", fontsize="small")

    ax = axes[3]
    digitized_t = results["digitized_time"] * ns
    ax.plot(t, results["digitizer_input"] * 1e3, color="tab:blue", label="Analog input")
    ax.step(digitized_t, results["reconstructed_voltage"] * 1e3, where="mid",
            color="black", label=f"Digitized ({DIGITIZER_RATE_HZ / 1e9:.0f} GS/s, {DIGITIZER_BITS}-bit)")
    ax.set_title("Digitizer")
    ax.set_ylabel("Voltage (mV)")
    ax.legend(loc="upper left")

    largest_arrival = (EVENTS[-1][0] + results["digitizer_cable_delay"]) * ns
    echo_time = largest_arrival + results["digitizer_cable_round_trip"] * ns
    inset = ax.inset_axes([0.05, 0.1, 0.33, 0.5])
    inset.plot(t, results["digitizer_input"] * 1e3, color="tab:blue")
    inset.step(digitized_t, results["reconstructed_voltage"] * 1e3, where="mid", color="black")
    inset.axvline(echo_time, color="tab:red", linestyle=":", linewidth=1)
    inset.set_xlim(echo_time - 15, echo_time + 30)
    inset.set_ylim(-15, 5)
    inset.set_title("Cable echo", fontsize="small")
    inset.tick_params(labelsize="small")
    inset.grid(True, alpha=0.3)
    ax.indicate_inset_zoom(inset, edgecolor="tab:red")

    for ax in (axes[0], axes[3]):
        ax.set_xlabel("Time (ns)")
    for ax in axes:
        ax.grid(True, alpha=0.3)

    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=120)
        print(f"\nSaved plot to {save_path}")
    else:
        plt.show()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--save", metavar="FILE", help="save the plots to FILE instead of showing them")
    args = parser.parse_args()

    results = run_chain()
    print_summary(results)
    plot(results, save_path=args.save)


if __name__ == "__main__":
    main()
