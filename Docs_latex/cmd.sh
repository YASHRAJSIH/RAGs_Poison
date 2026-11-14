
#!/bin/bash

OUTPUT="output.txt"

{
    echo "======================================"
    echo "       SYSTEM HARDWARE REPORT"
    echo "======================================"
    echo "Date: $(date)"
    echo "Hostname: $(hostname)"
    echo

    echo "========== SYSTEM =========="
    hostnamectl 2>&1
    echo

    echo "========== CPU =========="
    lscpu 2>&1
    echo

    echo "========== RAM =========="
    free -h 2>&1
    echo

    echo "========== MEMORY DETAILS =========="
    cat /proc/meminfo | head -20
    echo

    echo "========== GPU =========="
    lspci 2>&1 | grep -Ei 'vga|3d|display' || echo "No GPU detected"
    echo

    echo "========== NVIDIA GPU =========="
    nvidia-smi 2>&1 || echo "NVIDIA GPU not available"
    echo

    echo "========== GPU DEVICES =========="
    ls -l /dev/dri/ 2>&1 || echo "No GPU devices found"
    echo

    echo "========== DISKS =========="
    lsblk 2>&1
    echo

    echo "========== DISK SPACE =========="
    df -h 2>&1
    echo

    echo "========== VIRTUALIZATION =========="
    systemd-detect-virt 2>&1
    echo

    echo "========== CPU LIMIT =========="
    cat /sys/fs/cgroup/cpu.max 2>/dev/null || echo "Not available"
    echo

    echo "========== MEMORY LIMIT =========="
    cat /sys/fs/cgroup/memory.max 2>/dev/null || echo "Not available"
    echo

    echo "========== KERNEL =========="
    uname -a
    echo

    echo "======================================"
    echo "          REPORT COMPLETE"
    echo "======================================"

} > "$OUTPUT" 2>&1

echo "Hardware report saved successfully!"
echo "File: $(pwd)/$OUTPUT"
