"""The same receipt as an OpenLineage event, for a team that already collects those."""
import uuid

from openlineage.client.event_v2 import InputDataset, Job, OutputDataset, Run, RunEvent, RunState
from openlineage.client.facet_v2 import column_lineage_dataset, dataset_version_dataset, sql_job

PRODUCER = "https://example.com/shop-agent"


def event(receipt, when):
    fields = receipt["columns"]["result"]
    tables = sorted({name.split(".")[0] for group in receipt["columns"].values() for name in group})
    source = lambda name: column_lineage_dataset.InputField(namespace="shop", name=name.split(".")[0], field=name.split(".")[1])
    version = lambda: {"version": dataset_version_dataset.DatasetVersionDatasetFacet(datasetVersion=str(receipt["load"]))}
    return RunEvent(
        eventType=RunState.COMPLETE, eventTime=when, producer=PRODUCER, run=Run(runId=str(uuid.uuid4())),
        job=Job(namespace="shop-agent", name="answer", facets={"sql": sql_job.SQLJobFacet(query=receipt["sql"])}),
        inputs=[InputDataset(namespace="shop", name=table, facets=version()) for table in tables],
        outputs=[OutputDataset(namespace="shop-agent", name=receipt["id"], facets={"columnLineage": column_lineage_dataset.ColumnLineageDatasetFacet(
            fields={"value": column_lineage_dataset.Fields(inputFields=[source(name) for name in fields])})})])
