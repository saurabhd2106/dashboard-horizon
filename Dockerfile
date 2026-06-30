FROM apache/superset:4.1.1

USER root

# Database drivers, caching/broker client, and Prophet (forecast charts):
#   psycopg2-binary -> Postgres metadata DB (and Postgres analytics sources)
#   redis           -> cache + Celery broker/result backend
#   prophet         -> required by echarts_timeseries_line forecastEnabled
RUN pip install --no-cache-dir \
    psycopg2-binary==2.9.9 \
    redis==4.6.0 \
    python-dotenv==1.0.1 \
    prophet==1.1.5 \
    cmdstanpy==1.2.4

# Fail the image build early if Prophet is not importable.
RUN python -c "import prophet; print('prophet OK')"

USER superset
