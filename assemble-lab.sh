#!/usr/bin/env bash
# assemble-lab.sh — turn RAGs_Poison into a complete "lab-in-one-repo",
# structured like g-vidhulakripali/Security-Assistant-RAG-Project.
#
# Run from the ROOT of your RAGs_Poison checkout:
#   bash assemble-lab.sh
#
# It VENDORS the SUASecLab repos (flat copies, .git removed) like the reference
# repo does. That makes the repo large (workadventure is big). If you'd rather
# keep them as git submodules, see the note at the bottom.

set -euo pipefail

clone_flat() {              # $1 = git url, $2 = destination
  local url="$1" dest="$2"
  if [ -d "$dest" ]; then echo "skip  $dest (already exists)"; return; fi
  echo "clone $dest"
  GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 "$url" "$dest"
  rm -rf "$dest/.git"       # flatten: vendor the files into THIS repo
}

# 1) build system + WorkAdventure platform at the root
clone_flat https://github.com/SUASecLab/virtual-machines  virtual-machines
clone_flat https://github.com/SUASecLab/workadventure     workadventure

# 2) the SUASecLab services under repos/
mkdir -p repos
clone_flat https://github.com/SUASecLab/ethical-hacking-ctf            repos/ethical-hacking-ctf
clone_flat https://github.com/SUASecLab/manifest                       repos/manifest
clone_flat https://github.com/SUASecLab/maps                           repos/maps
clone_flat https://github.com/SUASecLab/sidecar                        repos/sidecar
clone_flat https://github.com/SUASecLab/vm-control                     repos/vm-control
clone_flat https://github.com/SUASecLab/websockify-go                  repos/websockify-go
clone_flat https://github.com/SUASecLab/workadventure-admin            repos/workadventure-admin
clone_flat https://github.com/SUASecLab/workadventure_admin_extensions repos/workadventure_admin_extensions
clone_flat https://github.com/novnc/noVNC                              repos/noVNC

# 3) drop YOUR target into the build system (your app is already in rag_small/)
if [ -f suasploitable-rag.pkr.hcl ]; then
  cp suasploitable-rag.pkr.hcl virtual-machines/
  echo "placed suasploitable-rag.pkr.hcl -> virtual-machines/"
fi
if [ -f rag.sh ]; then
  install -m 0755 rag.sh virtual-machines/scripts/programs/suasploitable/rag.sh
  echo "placed rag.sh -> virtual-machines/scripts/programs/suasploitable/"
fi

# 4) scaffolding folders (mirrors the reference layout)
mkdir -p network target/scripts .github
[ -f network/setup-network.sh ]     || printf '#!/usr/bin/env bash\n# TODO: isolated hacking network setup (see virtual-machines + SUASecLab report ch. 14)\n' > network/setup-network.sh
[ -f network/test-connectivity.sh ] || printf '#!/usr/bin/env bash\n# TODO: verify Kali can reach the RAG target on the hacking network\n' > network/test-connectivity.sh
chmod +x network/*.sh

# build.sh + CODEOWNERS (to match the reference exactly)
[ -f build.sh ] || printf '#!/usr/bin/env bash\n# Top-level build orchestrator (TODO)\n' > build.sh
chmod +x build.sh
[ -f .github/CODEOWNERS ] || printf '# Default owner for the repository - Project Lead\n*       @YASHRAJSIH\n' > .github/CODEOWNERS

echo
echo "Done. Review, then:"
echo "  git add -A && git commit -m 'Assemble SUASecLab lab monorepo around rag_small'"
echo
echo "To use git submodules instead of vendored copies: delete the cloned dirs,"
echo "then 'git submodule add <url> <path>' for each repo above (keeps them updatable,"
echo "keeps your repo small)."