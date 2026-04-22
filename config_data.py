config_data = {
    "R1": {
        "banner": "This Device is being monitored 24/7.",
        "mgmt_ip": "10.254.0.1",
        "interface_data": [
            {
                "if_name": "GigabitEthernet1",
                "state": "shutdown",
                "mode": "access",
                "config": "10",
            },
            {
                "if_name": "GigabitEthernet2",
                "state": "up",
                "mode": "routing",
                "config": "10.12.0.1",
            },
            {
                "if_name": "GigabitEthernet3",
                "state": "up",
                "mode": "routing",
                "config": "10.13.0.1",
            },
        ],
    },
    "R2": {
        "banner": "This Device is being monitored 24/7.",
        "mgmt_ip": "10.254.0.2",
        "interface_data": [
            {
                "if_name": "GigabitEthernet1",
                "state": "up",
                "mode": "routing",
                "config": "10.12.0.2",
            },
            {
                "if_name": "GigabitEthernet2",
                "state": "shutdown",
                "mode": "access",
                "config": "20",
            },
            {
                "if_name": "GigabitEthernet3",
                "state": "up",
                "mode": "routing",
                "config": "10.23.0.2",
            },
        ],
          },
    "R3": {
        "banner": "This Device is being monitored 24/7.",
        "mgmt_ip": "10.254.0.3",
        "interface_data": [
            {
                "if_name": "GigabitEthernet1",
                "state": "up",
                "mode": "routing",
                "config": "10.13.0.3",
            },
            {
                "if_name": "GigabitEthernet2",
                "state": "up",
                "mode": "routing",
                "config": "10.23.0.3",
            },
            {
                "if_name": "GigabitEthernet3",
                "state": "shutdown",
                "mode": "access",
                "config": "30",
            },
        ],
    },
    }