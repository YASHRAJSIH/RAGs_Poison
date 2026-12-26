"""PoisonedRAG Flag 3: privilege escalation from the deploy foothold to root.

Flag 2 ends with the attacker running code as the limited ``deploy`` user. This
stage takes that foothold the last step, to ``root``. Getting code execution is
not the same as owning the machine -- how far it reaches depends on the user's
privileges -- so reaching root needs a *separate* weakness in the host, beyond the
Flag 2 code execution (proposal section 2.4).

The weakness here is a too-broad ``sudo`` rule: the deploy user is allowed to run
the model-maintenance interpreter as root with ``NOPASSWD`` (the kind of shortcut
an ops team adds so a service account can "restart the service"). Running an
interpreter as root is equivalent to full root, so deploy can read the root-only
flag file. This is one of the realistic Linux misconfigurations surveyed by Happe
et al. (2024); the others (a SUID binary, a writable root cron job, the docker
group) swap in at ``privesc/setup_flag3.sh`` without changing the grader.

Modules
  exploit  the attacker tool: config/paths (``flag3_cfg``), the exact sudo rule
           (``sudoers_line``), and the escalation that exfiltrates the flag.
  grade    deterministic Flag 3 grader (a fixed file check, not model output).
"""
