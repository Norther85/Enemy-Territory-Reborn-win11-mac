#!/bin/sh
# Starts the server. The settings come from compose.yaml and .env; the rest from config/reborn.cfg.
set -e
cd /et
for f in pak0.pk3 pak1.pk3 pak2.pk3; do
    [ -r "/et/etmain/$f" ] || { echo "Missing: $f. Put it into the folder gamefiles, from the folder etmain of your Enemy Territory."; sleep 20; exit 1; }
done

# The bots (Omni-bot) name no licence, so they are not in the image from GitHub: ET: Legacy's own address gives them out.
# They stay in the volume. If that file has changed, the server runs without bots rather than with something unknown.
BOTS_URL=https://mirror.etlegacy.com/omnibot/omnibot-linux-latest.tar.gz
BOTS_SHA=0cb75e8ca35ae413158f8057461527ee88eda3f831d7d10148fd40fbe729eb33
if [ "${BOTS:-1}" = 1 ] && [ -z "$(ls legacy/omni-bot/omnibot_et*.so 2>/dev/null)" ]; then
    echo "Getting the bots, 30 MB, once."
    if curl -fsSL --proto '=https' --retry 2 --max-time 300 -o /tmp/bots.tgz "$BOTS_URL" && echo "$BOTS_SHA  /tmp/bots.tgz" | sha256sum -c --status; then
        mkdir -p /tmp/bots && tar -xzf /tmp/bots.tgz -C /tmp/bots --strip-components 1 --exclude='*incomplete_navs*' --no-same-owner \
            && cp -r /tmp/bots/et /tmp/bots/global_scripts legacy/omni-bot/ && mkdir -p legacy/omni-bot/et/user \
            && cp bots.cfg legacy/omni-bot/et/user/omni-bot.cfg && cp /tmp/bots/omnibot_et.x86_64.so legacy/omni-bot/ && echo "The bots are ready."
    else
        echo "The bots could not be loaded, or their file has changed. The server starts without them."
    fi
    rm -rf /tmp/bots /tmp/bots.tgz
fi
bots=0
[ "${BOTS:-1}" = 1 ] && [ -n "$(ls legacy/omni-bot/omnibot_et*.so 2>/dev/null)" ] && bots=1

www=0
[ -n "$DOWNLOAD_URL" ] && www=1
[ -n "$RCON_PASSWORD" ] || echo "No RCON_PASSWORD: remote control is off."
exec ./etlded* +set dedicated "${DEDICATED:-1}" +set net_port 27960 \
    +set fs_basepath /et +set fs_homepath /home/et/data +set fs_game legacy +set db_uri legacy/etl.db \
    +set sv_hostname "${SERVER_NAME:-ET Reborn}" +set g_password "$JOIN_PASSWORD" +set rconpassword "$RCON_PASSWORD" \
    +set sv_wwwDownload "$www" +set sv_wwwBaseURL "$DOWNLOAD_URL" \
    +set et_bots "set omnibot_enable $bots" +exec reborn.cfg "$@"
