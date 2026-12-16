Metabase Container
==================

The Metabase container provides analytics and visualization dashboards for OMERO and BIOMERO data. This page covers technical development and integration aspects.

.. note::
   For administrative setup, security configuration, and deployment procedures, see :doc:`../../sysadmin/metabase-admin`.


Why Metabase?
---------------------------------

Metabase provides a powerful analytics solution that integrates seamlessly with our OMERO and BIOMERO infrastructure:

* **Unified Data Visibility**: Direct connections to both OMERO and BIOMERO databases provide comprehensive analytics across our entire data ecosystem
* **Embedded in Workflow**: Dashboards integrate directly into OMERO.web, keeping analytics accessible within users' existing workflows
* **Real-time Insights**: Visual exploration of data and automated import metrics without leaving the platform
* **Customizable Views**: Tailored visualizations specific to BIOMERO that adapt to user context
* **Parameter-driven**: Dashboards dynamically respond to user identity and selections, providing personalized analytics
* **Low-code Development**: Build and modify sophisticated visualizations through both SQL and visual query builders

But mainly: they provide much-needed tracking of BIOMERO workflow progress and import progress.

Dashboard Development
---------------------

Access
~~~~~~

* Direct UI: http://localhost:3000 (container port 3000)
* Behind reverse proxy: typically available at ``/dashboard``

Dashboards in use
~~~~~~~~~~~~~~~~~

The supplied dashboards and their IDs are listed in
:ref:`metabase-standard-dashboards`. Both are published and embedded in
OMERO.web (via OMERO.biomero) using iFrames.

Embedding in OMERO.web
~~~~~~~~~~~~~~~~~~~~~~

* Requires a secret key: ``Settings > Admin settings > Embedding > Static embedding``  
  Regenerate the static embedding key there if needed.
* iFrame embedding supports parameters (e.g., user id) that can prefill dashboard filters. These parameters are provided by the OMERO.biomero app based on the logged-in OMERO user.
* See and test options via ``Sharing > Static embedding`` on the dashboard.

Editing dashboards
~~~~~~~~~~~~~~~~~~

* Open a dashboard and click ``Edit`` to add or modify cards (graphs/tables).
* Queries can be written in SQL or built via Metabase “Questions”.
* Cards can:

  - Link to other pages or set on-click behavior
  - Be connected to top-level filters (selectors) so they respond to filter changes (e.g., user/group)
* All changes are reflected immediately in embedded iFrames.

Adding a new dashboard
~~~~~~~~~~~~~~~~~~~~~~

1. Create a new dashboard and add your cards (SQL or Questions).
2. Enable static embedding and note the embed URL/parameters.
3. Add a new iFrame integration in the relevant front-end plugin (see OMERO.biomero docs for examples).
4. Align dashboard parameters with what the embedding app sends (e.g., user id).

Browse attached databases
~~~~~~~~~~~~~~~~~~~~~~~~~

* In Metabase, you can browse the connected databases (OMERO and BIOMERO Postgres) directly from the UI. This is visible to anyone with access to your Metabase instance.

.. _metabase-edit-dashboards:

Editing dashboards step by step
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Database connections, accounts, backups and dashboard upgrades are
administrator tasks, described in :doc:`../../sysadmin/metabase-admin`. To change
the supplied dashboards in place:

- Go to your metabase URL in a browser (e.g. localhost:3000 or whatever you mapped it to with your reverse proxy)
- Log in with your specific credentials
- Make all the changes you need to the 2 dashboards manually: Open the sidebar (Ctrl + .), click on the bookmarked dashboard and do a combination of the following:

**Edit dashboard layout and components:**

- Edit dashboard ("Edit dashboard" button, the pen icon below the Search bar)

  - to move around tables / graphs or to add new ones or remove current ones
  - Or hover over a table to change "Visualization options" like color highlights, or "Click behavior" like URL redirects
  - Or click on the filter buttons (like "Workflow" or "User") to change which values/columns on a table/graph they should filter

- Click Save (at the top) to keep your changes (or Cancel to discard them)

**Edit individual queries and visualizations:**

- Edit an existing table/graph by clicking on its title (e.g. "Biomero Workflow Progress"). This will open the view of just that one query and its result.

  - There is a button "Show editor" underneath the Search bar where you can change the query using Metabase's fancy filters etc. See the Metabase documentation for all the options.
  - Or (if it says "This question is written in SQL.") there is a "OPEN EDITOR" button where you can change the literal SQL query that creates this result for you. When you change something, you can click the play button (Ctrl + enter) to see the result live (or no results if you misformed your SQL). Another important factor in SQL queries in Metabase is the "Variables" which you see at the top (e.g. "User Name") and that are used in the query like "{{user_name}}". You can find more info and change their behavior on the right hand side at the "{x}" button. See also the "HELP" tab there. Also here you can use the "Run query" button to see your changes, very useful.
  - When you're happy, click "Save" and "Replace original question" to immediately have it changed on your dashboard. Or "Save as new question" if so inclined. To add new questions to your dashboard, go to "Edit dashboard" again.

The changes should take effect in Metabase and OMERO.web without any delays or restarts.


Related Documentation
---------------------

* :doc:`../../sysadmin/metabase-admin` - Administrative setup and security configuration
* :doc:`../../sysadmin/omero-biomero-admin` - OMERO.biomero plugin administration guide
* :doc:`omeroweb` - Web interface integration
* :doc:`../architecture` - System architecture
* :ref:`Provenance while the work happens <video-provenance-while-working>` - Short video about BIOMERO event history and live progress
* `Metabase Documentation <https://www.metabase.com/docs/>`_
