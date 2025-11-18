"""
Queue loader service for publishing data to message queues.
"""
import json
from typing import Any, Dict, List
import structlog

logger = structlog.get_logger()


class QueueLoader:
    """Service for loading data to message queues."""

    def __init__(self, queue_type: str, config: Dict[str, Any]):
        self.queue_type = queue_type
        self.config = config

    async def load(
        self,
        data: List[Dict[str, Any]],
        topic: str
    ) -> Dict[str, Any]:
        """
        Publish data to message queue.

        Args:
            data: Data records to publish
            topic: Queue/topic name

        Returns:
            Publish result statistics
        """
        if self.queue_type == "kafka":
            return await self._publish_kafka(data, topic)
        elif self.queue_type == "rabbitmq":
            return await self._publish_rabbitmq(data, topic)
        elif self.queue_type == "sqs":
            return await self._publish_sqs(data, topic)
        else:
            raise ValueError(f"Unsupported queue type: {self.queue_type}")

    async def _publish_kafka(
        self,
        data: List[Dict],
        topic: str
    ) -> Dict[str, Any]:
        """Publish to Kafka topic."""
        from kafka import KafkaProducer
        from app.core.config import settings

        producer = KafkaProducer(
            bootstrap_servers=self.config.get(
                'bootstrap_servers',
                settings.KAFKA_BOOTSTRAP_SERVERS
            ).split(','),
            value_serializer=lambda v: json.dumps(v).encode('utf-8'),
            key_serializer=lambda k: k.encode('utf-8') if k else None
        )

        messages_sent = 0
        try:
            for record in data:
                key = record.get('_key')
                producer.send(topic, key=key, value=record)
                messages_sent += 1

            producer.flush()

            logger.info(
                "Kafka publish completed",
                topic=topic,
                messages=messages_sent
            )

        finally:
            producer.close()

        return {"messages_sent": messages_sent, "topic": topic}

    async def _publish_rabbitmq(
        self,
        data: List[Dict],
        queue: str
    ) -> Dict[str, Any]:
        """Publish to RabbitMQ queue."""
        import pika

        connection = pika.BlockingConnection(
            pika.URLParameters(self.config.get('url', 'amqp://localhost'))
        )
        channel = connection.channel()

        # Declare queue
        channel.queue_declare(queue=queue, durable=True)

        messages_sent = 0
        try:
            for record in data:
                channel.basic_publish(
                    exchange='',
                    routing_key=queue,
                    body=json.dumps(record),
                    properties=pika.BasicProperties(
                        delivery_mode=2  # Persistent
                    )
                )
                messages_sent += 1

            logger.info(
                "RabbitMQ publish completed",
                queue=queue,
                messages=messages_sent
            )

        finally:
            connection.close()

        return {"messages_sent": messages_sent, "queue": queue}

    async def _publish_sqs(
        self,
        data: List[Dict],
        queue_url: str
    ) -> Dict[str, Any]:
        """Publish to AWS SQS queue."""
        import boto3
        from app.core.config import settings

        sqs = boto3.client(
            'sqs',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION
        )

        messages_sent = 0

        # Send in batches of 10 (SQS limit)
        batch_size = 10
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]

            entries = [
                {
                    'Id': str(j),
                    'MessageBody': json.dumps(record)
                }
                for j, record in enumerate(batch)
            ]

            response = sqs.send_message_batch(
                QueueUrl=queue_url,
                Entries=entries
            )

            messages_sent += len(response.get('Successful', []))

        logger.info(
            "SQS publish completed",
            queue=queue_url,
            messages=messages_sent
        )

        return {"messages_sent": messages_sent, "queue": queue_url}


class APILoader:
    """Service for loading data to external APIs."""

    async def load(
        self,
        data: List[Dict[str, Any]],
        endpoint: str,
        method: str = "POST",
        headers: Dict[str, str] = None,
        batch_size: int = 100
    ) -> Dict[str, Any]:
        """
        Load data to external API.

        Args:
            data: Data records to send
            endpoint: API endpoint URL
            method: HTTP method
            headers: Request headers
            batch_size: Records per request

        Returns:
            Load result statistics
        """
        import httpx

        records_sent = 0
        failed = 0

        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(0, len(data), batch_size):
                batch = data[i:i + batch_size]

                try:
                    if method.upper() == "POST":
                        response = await client.post(
                            endpoint,
                            json=batch,
                            headers=headers
                        )
                    elif method.upper() == "PUT":
                        response = await client.put(
                            endpoint,
                            json=batch,
                            headers=headers
                        )
                    else:
                        raise ValueError(f"Unsupported method: {method}")

                    response.raise_for_status()
                    records_sent += len(batch)

                except Exception as e:
                    logger.error(
                        "API load batch failed",
                        endpoint=endpoint,
                        batch_index=i,
                        error=str(e)
                    )
                    failed += len(batch)

        logger.info(
            "API load completed",
            endpoint=endpoint,
            records_sent=records_sent,
            failed=failed
        )

        return {
            "records_sent": records_sent,
            "failed": failed
        }
