#!/bin/bash
set -euo pipefail
ckan config-tool "$CKAN_INI" \
    "ckan.plugins = envvars" \
    "ckan.views.default_views = " \
    "search.facets.limit = 100" \
    "ckan.site_title = Research Data Catalogue" \
    "ckan.site_description = Public research metadata from Unity Catalog" \
    "ckan.site_about = Search reviewed public metadata. Each source retains its own terms and access decisions." \
    "ckan.auth.create_user_via_web = false" \
    "ckan.auth.create_user_via_api = false" \
    "ckan.auth.user_create_organizations = false" \
    "ckan.auth.create_unowned_dataset = false" \
    "ckan.auth.create_dataset_if_not_in_organization = false" \
    "ckan.auth.public_user_details = false" \
    "ckan.auth.anon_create_dataset = false" \
    "ckan.auth.reveal_private_datasets = false" \
    "ckan.tracking_enabled = false" \
    "extra_template_paths = /opt/portal/templates" \
    "extra_public_paths = /opt/portal/public"
exec /srv/app/start_ckan.sh
