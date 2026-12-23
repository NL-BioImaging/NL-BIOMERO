# Fallback source for the reader jars, used only when Maven cannot resolve them
# (see the zarr-deps stage). This is the last published image whose lib/server
# holds the omero-zarr-pixel-buffer 0.7.2 jars; the digest keeps it immutable.
FROM cellularimagingcf/omeroserver:1.9.0-beta.8@sha256:65a17750b7e247b0c09713c63e335db4d45d3b749aa4a954fa26d910d616761c AS zarr-fallback

# Resolve the published reader and its runtime dependencies together.
FROM maven:3.9-eclipse-temurin-11 AS zarr-deps
ARG OMERO_ZARR_PIXEL_BUFFER_VERSION
RUN test -n "$OMERO_ZARR_PIXEL_BUFFER_VERSION" || (echo "OMERO_ZARR_PIXEL_BUFFER_VERSION build arg is required" >&2; exit 1)
COPY server/zarr-pixel-buffer/pom.xml /build/pom.xml
COPY server/zarr-pixel-buffer/fallback-0.7.2.sha256 /build/fallback-0.7.2.sha256
# Maven is the normal path. If it fails (for example artifacts.glencoesoftware.com,
# the only host serving 0.7.2, is down), copy the jars listed in
# fallback-0.7.2.sha256 from the zarr-fallback stage instead, after a loud warning.
# The fallback only applies to 0.7.2 and every copied jar is checked against the list.
# Any Maven failure triggers it (not only network errors); the log is printed first.
# /deps/SOURCE records which path was used (see the final stage).
RUN --mount=type=bind,from=zarr-fallback,source=/opt/omero/server/OMERO.server-5.6.18-ice36/lib/server,target=/fallback \
    set -eu; \
    if ! mvn -B -q -f /build/pom.xml dependency:copy-dependencies \
            -Domero.zarr.pixel.buffer.version=$OMERO_ZARR_PIXEL_BUFFER_VERSION \
            -DincludeScope=runtime \
            -Dmdep.stripVersion=true \
            -DoutputDirectory=/deps > /tmp/mvn.log 2>&1; then \
        echo "WARNING: Maven could not resolve omero-zarr-pixel-buffer $OMERO_ZARR_PIXEL_BUFFER_VERSION; Maven output follows." >&2; \
        cat /tmp/mvn.log >&2; \
        if [ "$OMERO_ZARR_PIXEL_BUFFER_VERSION" != "0.7.2" ]; then \
            echo "ERROR: the fallback only has omero-zarr-pixel-buffer 0.7.2, not $OMERO_ZARR_PIXEL_BUFFER_VERSION." >&2; \
            exit 1; \
        fi; \
        echo "WARNING: using the fallback jars from cellularimagingcf/omeroserver:1.9.0-beta.8; checking their checksums." >&2; \
        rm -rf /deps; mkdir -p /deps; \
        awk '{print $2}' /build/fallback-0.7.2.sha256 | while read -r jar; do cp "/fallback/$jar" /deps/; done; \
        (cd /deps && sha256sum -c /build/fallback-0.7.2.sha256); \
        echo "fallback: cellularimagingcf/omeroserver:1.9.0-beta.8" > /deps/SOURCE; \
    else \
        echo "maven" > /deps/SOURCE; \
    fi; \
    if [ "$OMERO_ZARR_PIXEL_BUFFER_VERSION" = "0.7.2" ]; then \
        echo "610022287308a20b5145c1b9cc5f4a4fe0fe0b7ce45a77013ed954aff793e312  /deps/omero-zarr-pixel-buffer.jar" | sha256sum -c -; \
    fi

FROM openmicroscopy/omero-server:5.6.18-1

ARG BIOMERO_SCRIPTS_VERSION
ARG LABEL2ROIS_VERSION

# ARG BIOMERO_SCRIPTS_BRANCH=master

ENV OMERO_DIST=/opt/omero/server/OMERO.server

# Upload scripts for omero-server user
# COPY --chown=omero-server:omero-server scripts/slurm/* /opt/omero/server/OMERO.server/lib/scripts/slurm/
USER root
RUN echo 'skip_if_unavailable=True' >> /etc/dnf/dnf.conf
RUN yum -y install git
USER omero-server

# Configuration files - use shell script for restore
ADD server/00-restore-config.sh* /startup/
# LDAP configuration - add with correct values
# ADD server/01-ldap-config.omero /opt/omero/server/config/

# Development option: uncomment the branch ARG and ADD/RUN block below, and
# comment the release RUN block. The branch head invalidates the clone layer.
# ADD "https://api.github.com/repos/NL-BioImaging/biomero-scripts/commits/${BIOMERO_SCRIPTS_BRANCH}" /latest_commit_biomero_scripts
# RUN cd $OMERO_DIST/lib/scripts/ && \
#     git clone --depth 1 --branch ${BIOMERO_SCRIPTS_BRANCH} --single-branch https://github.com/NL-BioImaging/biomero-scripts.git biomero && \
#     rm -f biomero/admin/Example_Minimal_Slurm_Script.py && \
#     rm -f biomero/__workflows/SLURM_CellPose_Segmentation.py

# Release option: install the tag selected by BIOMERO_SCRIPTS_VERSION.
RUN test -n "$BIOMERO_SCRIPTS_VERSION" || (echo "BIOMERO_SCRIPTS_VERSION build arg is required" >&2; exit 1)
RUN cd $OMERO_DIST/lib/scripts/ && \
    git clone --depth 1 --branch ${BIOMERO_SCRIPTS_VERSION} --single-branch https://github.com/NL-BioImaging/biomero-scripts.git biomero && \
    rm -f biomero/admin/Example_Minimal_Slurm_Script.py && \
    rm -f biomero/__workflows/SLURM_CellPose_Segmentation.py

# Do not expose repository tests as runnable OMERO scripts.
RUN rm -rf $OMERO_DIST/lib/scripts/biomero/tests || true

# Install the Figure-to-PDF script for OMERO.figure plugin (versioned)
RUN curl -o $OMERO_DIST/lib/scripts/omero/figure_scripts/Figure_To_Pdf.py \
    https://raw.githubusercontent.com/ome/omero-figure/v7.4.1/omero_figure/scripts/omero/figure_scripts/Figure_To_Pdf.py

# Install Labels2Rois (versioned)
RUN curl -o $OMERO_DIST/lib/scripts/omero/util_scripts/Labels2Rois.py \
    https://raw.githubusercontent.com/Cellular-Imaging-Amsterdam-UMC/label2rois/${LABEL2ROIS_VERSION}/Labels2Rois.py

# Overwrite ICE configuration
# COPY ice.config $OMERO_DIST/etc/templates/
# Overwrite startup run
# COPY 99-run.sh /startup/99-run.sh

# entrypoint from omero-server dockerfile: 
# run all /startup/* scripts in alphabetic/numerical order.

# Install ZARR support dependencies for BIOMERO.importer remote ZARR file rendering.
# Jars resolved in the zarr-deps stage are added to lib/server, skipping any
# library OMERO.server already ships so its own versions stay on the classpath.
# Replace any older reader JAR so exactly one reader implementation is installed.
COPY --from=zarr-deps --chown=omero-server:omero-server /deps /tmp/zarr-deps
RUN set -eu; \
    for jar in /tmp/zarr-deps/*.jar; do \
        name="$(basename "$jar" .jar)"; \
        provided=false; \
        for existing in "$OMERO_DIST/lib/server/$name.jar" "$OMERO_DIST/lib/server/$name"-[0-9]*.jar; do \
            [ -f "$existing" ] || continue; \
            if [ "$name" = "omero-zarr-pixel-buffer" ]; then \
                rm -f "$existing"; \
            else \
                provided=true; \
            fi; \
        done; \
        if [ "$provided" = true ]; then \
            echo "Skipping $name (provided by OMERO.server)"; \
        else \
            cp "$jar" "$OMERO_DIST/lib/server/"; \
        fi; \
    done && \
    cp /tmp/zarr-deps/SOURCE /opt/omero/server/zarr-deps-source && \
    rm -rf /tmp/zarr-deps
