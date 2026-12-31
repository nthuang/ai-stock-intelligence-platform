# Reuse the local dependency installation. Run only the updated application tree.
FROM market-fictional-optional:20261211
WORKDIR /srv/observatory
COPY backend ./backend
COPY models /models
COPY --chown=1000:1000 --chmod=700 start.sh ./start.sh
USER root
RUN install -d -m 0700 -o 1000 -g 1000 /srv/keys
USER appuser
CMD ["./start.sh"]
