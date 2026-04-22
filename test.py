import config_module
# print (config_module.config_data)

for i, j in config_module.config_data.items():
    print("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
    print("banner + {} + ".format(j["banner"]))
    print("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
    print("\ninterface GigabitEthernet4")
    print("ip address {} 255.255.255.0".format(j["mgmt_ip"]))
    for k in j["interface_data"]:
        print("!")
        print("interface {}".format(k["if_name"]))
        if k["state"] == "shutdown":
            print("shutdown")
        else:
            print(" no shutdown")
        
        if k["mode"] == "access":
            print("switctport mode access")
            print ("switchport access vlan {}".format(k["config"]))
        else:
            print("ip address {} 255.255.255.0".format(k["config"]))
            
#