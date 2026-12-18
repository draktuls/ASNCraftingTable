"""Lightweight metadata for schemas available in the live coder.

Keep this separate from the UMTS-only generator schema list: these entries
describe runtime Pycrate namespaces and corpus locations without importing
the sizeable generated modules at startup.
"""

SCHEMA_PATHS = {
    'r3': 'r3/umts', 'r11': 'r11/umts', 'r14': 'r14/umts', 'r19': 'r19/umts',
    'lte-r11': 'r11/lte', 'lte-r18': 'r18/lte', 'nb-iot-r13': 'r13/nb-iot',
    'nb-iot-r18': 'r18/nb-iot', 'nr-r15': 'r15/nr', 'nr-r18': 'r18/nr',
}
SCHEMA_LABELS = {
    'r3': 'UMTS Release 3', 'r11': 'UMTS Release 11',
    'r14': 'UMTS Release 14', 'r19': 'UMTS Release 19',
    'lte-r11': 'LTE Release 11', 'lte-r18': 'LTE Release 18', 'nb-iot-r13': 'NB-IoT Release 13',
    'nb-iot-r18': 'NB-IoT Release 18', 'nr-r15': '5G NR Release 15', 'nr-r18': '5G NR Release 18',
}

# (Pycrate module, tuple of allowed namespace classes), imported only by
# release_schema.namespaces. Modules/classes remain lazy until a schema is used.
PYCRATE_NAMESPACES = {
    'lte-r11': ('rrc_lte_r11_ref', None),
    'nb-iot-r13': ('rrc_nb_iot_r13_ref', None),
    'nr-r15': ('rrc_nr_r15_ref', None),
    'lte-r18': ('pycrate_asn1dir.RRCLTE', (
        'EUTRA_InterNodeDefinitions', 'EUTRA_RRC_Definitions',
        'EUTRA_Sidelink_Preconf', 'EUTRA_UE_Variables', 'PC5_RRC_Definitions')),
    'nb-iot-r18': ('pycrate_asn1dir.RRCLTE', (
        'NBIOT_InterNodeDefinitions', 'NBIOT_RRC_Definitions', 'NBIOT_UE_Variables')),
    'nr-r18': ('pycrate_asn1dir.RRCNR', (
        'NR_InterNodeDefinitions', 'NR_RRC_Definitions', 'NR_Sidelink_DiscoveryMessage',
        'NR_Sidelink_Preconf', 'NR_UE_Variables', 'PC5_RRC_Definitions')),
}
PYCRATE_CLASS_PREFIXES = {'lte-r11': 'LTE11Ref-', 'nb-iot-r13': 'NB13Ref-', 'nr-r15': 'NR15Ref-'}
