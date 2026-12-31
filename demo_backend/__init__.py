"""QEP Demo Backend — a fake order-fulfilment system for QEP to test.

It exists so the reference architecture has something realistic to drive:
many dependent steps, slow downstream calls, background processing that
must be polled, enforced state transitions, and injectable failures.
It is the system *under test*, not part of the template you copy.
"""
