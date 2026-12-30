# The server, built from ET: Legacy's source in ../etlegacy. "game" and "web" (map downloads) are what GitHub
# builds and gives out: no game files in them, and no bots, which name no licence. "game-bots" is for building at home.
FROM debian:trixie-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake ninja-build git zip unzip curl ca-certificates \
        zlib1g-dev libminizip-dev libsqlite3-dev liblua5.4-dev libcjson-dev libssl-dev libcurl4-openssl-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY etlegacy /src
# CI and CI_ETL_DESCRIBE: the version's full name, the same in every part we build (VERSION).
COPY VERSION /VERSION
RUN git config --global --add safe.directory /src \
    && export CI=true CI_ETL_DESCRIBE="$(cat /VERSION)" \
    && cmake -S . -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release \
        -DCROSS_COMPILE32=OFF -DBUNDLED_LIBS=OFF -DBUILD_CLIENT=OFF -DBUILD_SERVER=ON -DBUILD_MOD=ON \
        -DFEATURE_AUTOUPDATE=OFF -DINSTALL_EXTRA=OFF \
    && cmake --build /build
# The mod file goes to every player, so it needs the parts of every system. Linux's are in it already; those built
# on Windows and on a Mac come from server/parts.
COPY server/parts/ /parts/
RUN cd /parts && rm -f README.md && if [ -n "$(ls)" ]; then zip -q -X /build/legacy/legacy_*.pk3 *; fi \
    && unzip -l /build/legacy/legacy_*.pk3 | grep -E ' (cgame|ui)[._][^/]*$'

# The bots (Omni-bot), from tools/get_bots.py.
FROM debian:trixie-slim AS bots
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake ninja-build \
        libboost-filesystem-dev libboost-regex-dev libboost-date-time-dev libboost-system-dev && rm -rf /var/lib/apt/lists/*
COPY bots/source/0.83/Omnibot /src
RUN cmake -S /src -B /build -G Ninja -DCMAKE_BUILD_TYPE=Release -DOMNIBOT_RTCW=OFF -DOMNIBOT_STATIC_BOOST=OFF -DCMAKE_CXX_FLAGS=-w -DCMAKE_C_FLAGS=-w \
    && cmake --build /build && mkdir /out && find /build -name 'omnibot_et*.so' -exec cp {} /out/ \; && strip /out/* && ls -l /out

FROM debian:trixie-slim AS game
RUN apt-get update && apt-get install -y --no-install-recommends \
        zlib1g libminizip1t64 libsqlite3-0 liblua5.4-0 libcjson1 libssl3t64 libcurl4t64 \
        libboost-filesystem1.83.0 libboost-regex1.83.0 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd -m -u 1000 et
WORKDIR /et
COPY --from=build /build/etlded* /et/
COPY --from=build /build/legacy/qagame* /et/legacy/
COPY --from=build /build/legacy/legacy_*.pk3 /et/legacy/
COPY server/bots.cfg /et/bots.cfg
COPY etlegacy/misc/etmain/ /et/etmain/
COPY server/config/ /et/etmain/
COPY server/start.sh /et/start.sh
# the original files come from the folder /paks
RUN chmod +x /et/start.sh && mkdir -p /home/et/data/legacy /home/et/data/etmain /et/legacy/omni-bot && chown -R et:et /home/et /et/legacy/omni-bot \
    && for n in 0 1 2; do ln -s /paks/pak$n.pk3 /et/etmain/pak$n.pk3; done
USER et
EXPOSE 27960/udp
ENTRYPOINT ["/et/start.sh"]

FROM game AS game-bots
COPY --chown=et:et bots/data/ /et/legacy/omni-bot/
COPY --chown=et:et --from=bots /out/ /et/legacy/omni-bot/
COPY --chown=et:et server/bots.cfg /et/legacy/omni-bot/et/user/omni-bot.cfg

FROM nginx:1.29-alpine AS web
COPY server/web.conf /etc/nginx/conf.d/default.conf
COPY --from=build /build/legacy/legacy_*.pk3 /srv/dl/legacy/
