# ADR-001: Apache Kafka with KRaft Mode as Event Streaming Backbone

- **Document ID**: `ADR-001`
- **Category**: adr
- **Version**: 1.2
- **Status**: ACTIVE
- **Effective Date**: 2025-03-14
- **Owner**: Platform Architecture Guild

## 1. Context and Problem Statement

Helios Cloud Systems processes 1.8 million telemetry and billing events per second across three core regions (us-east-1, us-west-2, eu-central-1). The legacy RabbitMQ federation exhibited split-brain queues during regional network partitions and exceeded 450 ms p99 publish latency under burst replay.

Platform Architecture evaluated Apache Kafka 3.8 in ZooKeeper-less KRaft mode against Apache Pulsar and AWS Kinesis Data Streams to establish a unified, replayable event backbone.

## 2. Decision Outcome

Helios Cloud Systems standardizes on Apache Kafka 3.8 running in KRaft quorum mode with 5 dedicated controller nodes per region and a replication factor of 3 (`min.insync.replicas=2`).

All Tier-0 billing and audit topics enforce compacted plus time-bounded retention of 14 days on NVMe brokers and 365 days in S3-compatible tiered storage. Schema evolution uses Confluent-compatible Avro schemas with BACKWARD_TRANSITIVE compatibility enforced in CI.

## 3. Performance Targets and Consequences

End-to-end producer ack (`acks=all`) to consumer availability must remain below 35 ms at p99 under nominal load and below 95 ms at p99 during single-broker failover.

Migration from RabbitMQ eliminated ZooKeeper operational overhead by 42% in SRE toil hours, while requiring consumer teams to adopt idempotent offset tracking using transactional outbox tables.
