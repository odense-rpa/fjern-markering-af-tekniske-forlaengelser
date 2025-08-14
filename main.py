import asyncio
import logging
import sys
from dotenv import load_dotenv
import os
import datetime

from automation_server_client import AutomationServer, Workqueue, WorkItemError, Credential
from momentum_client.manager import MomentumClientManager
from odk_tools.tracking import Tracker

load_dotenv()

tracker: Tracker
momentum: MomentumClientManager
proces_navn = "Fjern markering af tekniske forlængelser"



async def populate_queue(workqueue: Workqueue):
    logger = logging.getLogger(__name__)

    # Define filters for fetching citizens with tag "Teknisk forlængelse - sygedagpenge"
    filters = [
        {
            "customFilter": "active",
            "fieldName": "tags/id",
            "values": [
                None,
                None,
                None,
                None,
                "f3fb89b0-d441-4e0d-815b-b851d56e78c6"
            ]
        }
    ]

    # Initialize Momentum client manager and Borgere client
    try:
        borgere = momentum._borgere_client.hent_borgere(filters=filters)
        
        for borger in borgere['data']:
            # if borger['cpr'] != "XXXXXXXXXX":
            #     continue
            workqueue.add_item(
                data={
                    'cpr': borger['cpr'],
                    'målgruppe' : borger['targetGroupCode'],
                    'forlængelsesårsag': borger.get('prolongation', {}).get('reasonName') if isinstance(borger.get('prolongation'), dict) else "",
                },
                reference=borger['cpr'],
            )
    except Exception as e:
        logger.error(f"Error fetching citizens: {e}")
        print(f"Error fetching citizens: {e}")
        return



async def process_workqueue(workqueue: Workqueue):
    logger = logging.getLogger(__name__)

    logger.info("Hello from process workqueue!")

    for item in workqueue:
        with item:
            data = item.data  # Item data deserialized from json as dict
            expected_reason = ('Der udbetales sygedagpenge ud over begrænsningen i § 24, '
                    'fordi der ikke er modtaget en afgørelse om forlængelse '
                    'eller ophør af anden årsag')
 
            try:
                # Hvis borger er en 6.6 og har korrekt forlængelsesårsag, så kan vi skippe.
                if data["målgruppe"] == "6.6" and data["forlængelsesårsag"] == expected_reason:
                    continue

                # Process the item here
                borger = momentum._borgere_client.hent_borger(data['cpr'])
                borgers_markeringer = momentum._borgere_client.hent_markeringer(borger)
                teknisk_forlængelse_markering = next((m for m in borgers_markeringer if m['tag']['title'] == "Teknisk forlængelse - sygedagpenge"), None)

                if teknisk_forlængelse_markering:
                    momentum._borgere_client.afslut_markering(teknisk_forlængelse_markering, datetime.datetime.today())
                    tracker.track_task(proces_navn)
                    logger.info(f"Removed technical prolongation marker for {data['cpr']}")


            except WorkItemError as e:
                # A WorkItemError represents a soft error that indicates the item should be passed to manual processing or a business logic fault
                logger.error(f"Error processing item: {data}. Error: {e}")
                item.fail(str(e))


if __name__ == "__main__":
    ats = AutomationServer.from_environment()

    workqueue = ats.workqueue()

    # Initialize external systems for automation here..
    tracking_credential = Credential.get_credential("Odense SQL Server")
    tracker = Tracker(
        username=tracking_credential.username, password=tracking_credential.password
    )

    momentum = MomentumClientManager(
    base_url=os.getenv("BASE_URL"),
    client_id=os.getenv("CLIENT_ID"),
    client_secret=os.getenv("CLIENT_SECRET"),
    api_key=os.getenv("API_KEY"),
    resource=os.getenv("RESOURCE"),
)

    # Queue management
    if "--queue" in sys.argv:
        workqueue.clear_workqueue("new")
        asyncio.run(populate_queue(workqueue))
        exit(0)

    # Process workqueue
    asyncio.run(process_workqueue(workqueue))
