"""
Components for simulating an analog-to-digital signal chain.

Every class can be imported straight from the package, e.g.
    from ComponentClasses import Generator, Cable, Amplifier

    sources/       Generator
    interconnect/  Cable, Connector, Splitter, Terminator
    electronics/   Amplifier, EdgeDiscriminator, ConstantFractionDiscriminator, Digitizer
    analysis/      CircuitAnalyzer
"""
from .sources import Generator
from .interconnect import Cable, Connector, Splitter, Terminator
from .electronics import Amplifier, ConstantFractionDiscriminator, Digitizer, EdgeDiscriminator
from .analysis import CircuitAnalyzer

__all__ = [
    "Generator",
    "Cable",
    "Connector",
    "Splitter",
    "Terminator",
    "Amplifier",
    "ConstantFractionDiscriminator",
    "Digitizer",
    "EdgeDiscriminator",
    "CircuitAnalyzer",
]
