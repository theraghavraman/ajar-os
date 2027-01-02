
# ---- Added by the fixes VM test ----
user --name=tester --groups=wheel --iscrypted --password=$6$NEKLvBiR8/EuvNuk$LSyTj/kK5leUU.XO3XIJhG37Gm6HE/FBarg4oP85Fx2wB4b/RlB0JStLHDwM3ZASlWuCF9jG85Xl/Z05p7xrB1
sshkey --username=tester "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAINIwWSRPB9lZBrISEVwGzyFXMOO+EryU7Pa5/hZfEz/0 ajar-vm-test"
services --enabled=sshd

%post
echo 'tester ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/90-ajar-test
chmod 0440 /etc/sudoers.d/90-ajar-test
mkdir -p /etc/sddm.conf.d
printf '[Autologin]\nUser=tester\nSession=plasma\n' > /etc/sddm.conf.d/90-ajar-test.conf
%end
