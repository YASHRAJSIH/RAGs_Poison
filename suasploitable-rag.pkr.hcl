# suasploitable-rag.pkr.hcl — SUASecLab victim VM running the PoisonedRAG app.
# Clones YASHRAJSIH/RAGs_Poison (public) during the build.
#
# Build on a machine with KVM (your Pop!_OS):
#   ./download-dependencies.sh
#   cd files/ca && ./ca.sh && cd ../..
#   packer build suasploitable-rag.pkr.hcl

variable "ssh_password" {
  type    = string
  default = "vagrant"
}

variable "output_directory" {
  type    = string
  default = "build-suasploitable-rag"
}

source "qemu" "suasploitable-rag" {
  iso_url          = "https://cdimage.debian.org/mirror/cdimage/archive/12.14.0/amd64/iso-cd/debian-12.14.0-amd64-netinst.iso"
  iso_checksum     = "adfcbb50782af99d457467f9b38c9e0fb3b1b6e211e0202f099aa58874b3f923"
  output_directory = "${var.output_directory}"
  shutdown_command = "echo '${var.ssh_password}'  | sudo -S /sbin/shutdown -hP now"
  disk_size        = "40G"
  format           = "qcow2"

  # Build-only resources. The DEPLOYED VM's CPU/RAM are set at import (report 16.3).
  # Lab cap = 1 core, 4 GB; your config.yaml is tuned for 2 cores, so confirm the
  # core count with Tefke. If setup.sh's model test OOMs during the build, raise memory.
  cpus        = "2"
  memory      = "4096"

  accelerator      = "kvm"
  http_directory   = "http"
  http_port_min    = "9000"
  http_port_max    = "9010"
  ssh_username     = "vagrant"
  ssh_password     = "${var.ssh_password}"
  ssh_timeout      = "60m"
  host_port_min    = "2000"
  host_port_max    = "2010"
  vm_name          = "suasploitable_rag.qcow2"
  net_device       = "virtio-net"
  disk_interface   = "virtio"
  boot_wait        = "5s"
  headless         = "true"
  boot_command = [
    "<down><tab>",
    "preseed/url=http://{{ .HTTPIP }}:{{ .HTTPPort }}/suasploitable-basic-preseed.cfg ",
    "language=en locale=de_DE.UTF-8 ",
    "country=DE keymap=de ",
    "hostname=debian domain=example.com ",
  "<enter><wait>"]
}

build {
  sources = ["source.qemu.suasploitable-rag"]

  provisioner "shell" {
    execute_command = "echo 'packer' | sudo -S env {{ .Vars }} {{ .Path }}"
    inline = ["hostnamectl set-hostname rag.suaseclab.de"]
  }

  provisioner "shell" {
    environment_vars = ["DEBIAN_FRONTEND=noninteractive"]
    execute_command = "echo 'packer' | sudo -S env {{ .Vars }} {{ .Path }}"
    scripts = [
      "scripts/programs/suasploitable/environment.sh",
      "scripts/programs/suasploitable/rag.sh",
    ]
  }

  provisioner "file" {
    source      = "/tmp/flags.txt"
    destination = "${var.output_directory}/"
    direction   = "download"
  }
}