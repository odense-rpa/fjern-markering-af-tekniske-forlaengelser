import asyncio
import logging
import sys
import datetime

from automation_server_client import AutomationServer, Workqueue, WorkItemError, Credential
from momentum_client.manager import MomentumClientManager
from odk_tools.tracking import Tracker


tracker = None
momentum = None
proces_navn = "Fjern markering af tekniske forlængelser"
logger = logging.getLogger(proces_navn)



async def populate_queue(workqueue: Workqueue):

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
        borgere = momentum.borgere.hent_borgere(filters=filters)
        
        for borger in borgere['data']:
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
        return



async def process_workqueue(workqueue: Workqueue):

    for item in workqueue:
        with item:
            data = item.data  # Item data deserialized from json as dict
            expected_reasons = (
                'Der udbetales sygedagpenge ud over begrænsningen i § 24, '
                'fordi der ikke er modtaget en afgørelse om forlængelse '
                'eller ophør af anden årsag',
                'Teknisk forlænget § 24. Der udbetales sygedagpenge ud over begrænsningen i § 24, '
                'fordi der ikke er modtaget en afgørelse om forlængelse '
                'eller ophør af anden årsag',
            )
 
            try:
                # Hvis borger er en 6.6 og har korrekt forlængelsesårsag, så kan vi skippe.
                if data["målgruppe"] == "6.6" and data["forlængelsesårsag"] in expected_reasons:
                    continue

                # Process the item here
                borger = momentum.borgere.hent_borger(data['cpr'])
                borgers_markeringer = momentum.borgere.hent_markeringer(borger)
                teknisk_forlængelse_markering = next((m for m in borgers_markeringer if m['tag']['title'] == "Teknisk forlængelse - sygedagpenge" and m['end'] is None), None)
                
                # Hvis ['end'] er inden for 10 dage og ikke None, så kan vi skippe.
                if teknisk_forlængelse_markering and teknisk_forlængelse_markering.get('end') is not None:
                    end_date = datetime.datetime.fromisoformat(teknisk_forlængelse_markering['end'])
                    # Remove timezone info to make it comparable with datetime.today()
                    if end_date.tzinfo is not None:
                        end_date = end_date.replace(tzinfo=None)
                    if end_date <= datetime.datetime.today() + datetime.timedelta(days=10):
                        continue

                if teknisk_forlængelse_markering:
                    momentum.borgere.afslut_markering(teknisk_forlængelse_markering, datetime.datetime.today())
                    tracker.track_task(proces_navn)
                    logger.info(f"Removed technical prolongation marker for {data['cpr']}")


            except WorkItemError as e:
                # A WorkItemError represents a soft error that indicates the item should be passed to manual processing or a business logic fault
                logger.error(f"Error processing item: {data}. Error: {e}")
                item.fail(str(e))


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO        
    )

    ats = AutomationServer.from_environment()
    workqueue = ats.workqueue()

    tracking_credential = Credential.get_credential("Odense SQL Server")
    tracker = Tracker(
        username=tracking_credential.username, password=tracking_credential.password
    )

    momentum_credential = Credential.get_credential("Momentum - produktion")
    momentum = MomentumClientManager(
        base_url=momentum_credential.data["base_url"],
        client_id=momentum_credential.username,
        client_secret=momentum_credential.password,
        api_key=momentum_credential.data["api_key"],
        resource=momentum_credential.data["resource"],
    )

    logger = logging.getLogger(__name__)

    # Queue management
    if "--queue" in sys.argv:
        workqueue.clear_workqueue("new")
        asyncio.run(populate_queue(workqueue))
        exit(0)

    # Process workqueue
    asyncio.run(process_workqueue(workqueue))
