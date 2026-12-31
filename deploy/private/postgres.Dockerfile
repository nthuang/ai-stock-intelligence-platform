FROM postgres:17
COPY --chmod=644 vector.so /usr/lib/postgresql/17/lib/
COPY --chmod=644 vector.control vector--0.8.2.sql /usr/share/postgresql/17/extension/
# Unix peer authentication maps the non-root API uid to its read-only database role.
RUN useradd --no-create-home --uid 1000 appuser && postgres --version | grep '17.12'
