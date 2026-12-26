## Software for my self-developed FlipDot display controller

This code was written, expanded, rewritten and expanded more over the years.
It was originally written in Micropython and then translated to Python for the Raspberry Pi.
This also means that the code is not as optimized as it should be…
If you mind that, write your own ;) 

Also keep in mind that this was written for my very specific use cases so you might not be able 
to use it without modifications. 

### Hardware

The hardware sources can be found [here](https://github.com/Qeteshpony/Flipdot-Controller).


### Tests

The tests replace the GPIO library and run without the hardware: `python -m unittest discover -s tests -t .`
