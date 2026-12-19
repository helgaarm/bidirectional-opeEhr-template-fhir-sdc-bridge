#!/bin/sh
# Run only in the pinned build stage with the verified update set mounted read-only.
set -eu
export LC_ALL=C DEBIAN_FRONTEND=noninteractive TZ=UTC
cd /updates
touch /tmp/began
sha256sum --check --strict SHA256SUMS
gpgv --keyring /usr/share/keyrings/ubuntu-archive-keyring.gpg --status-fd 1 InRelease > /tmp/signature
test "$(awk '$2 == "VALIDSIG" {print $3}' /tmp/signature)" = "$(cat signer)"
test "$(dpkg --print-architecture)" = amd64

inventory() {
    dpkg-query -W -f='${Package} ${Version} ${Architecture} ${Status}\n'
}
inventory > /tmp/before
awk 'NR == FNR {old[$1]=$2; new[$1]=$3; next}
     $1 in old {
        if ($2 != old[$1] || $3 != "amd64") exit 1
        $2=new[$1]
        delete old[$1]
     }
     {print}
     END {if (length(old) != 0) exit 1}' versions /tmp/before > /tmp/expected
set --
while read -r package old fixed; do
    test "$(dpkg-deb -f "$package.deb" Package)" = "$package"
    test "$(dpkg-deb -f "$package.deb" Architecture)" = amd64
    test "$(dpkg-deb -f "$package.deb" Version)" = "$fixed"
    dpkg --compare-versions "$fixed" gt "$old"
    set -- "$@" "./$package.deb"
done < versions
test "$#" -eq 7
dpkg --log=/dev/null --install "$@"
dpkg --audit > /tmp/audit
test ! -s /tmp/audit
inventory > /tmp/after
cmp /tmp/expected /tmp/after
# Discard builder-specific inode numbers without creating a timestamped VFS whiteout.
# ldconfig rebuilds this auxiliary cache as needed. Keep the runtime /etc/ld.so.cache.
: > /var/cache/ldconfig/aux-cache
touch -d @0 /var/lib/dpkg/lock /var/lib/dpkg/lock-frontend
find /usr /var /etc /root -xdev -cnewer /tmp/began -exec touch -h -d @0 {} +
