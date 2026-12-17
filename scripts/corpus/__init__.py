"""Example corpus generation and validation stages."""

# Each stage runs in a separate process because the ASN.1 runtimes hold state.
DEFAULT_STAGES = (
    'generator_examples', 'bcch_examples', 'rrc_examples', 'network_examples',
    'downlink_examples', 'post_setup_examples', 'r3_audit', 'transport_audit',
)
