{{/* Common labels & naming helpers for the AegisAI chart. */}}

{{- define "aegisai.name" -}}
aegisai
{{- end -}}

{{- define "aegisai.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "aegisai.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "aegisai.labels" -}}
app.kubernetes.io/name: {{ include "aegisai.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: aegisai
aegisai.techd.com/cell: {{ .Values.global.cellId | quote }}
{{- end -}}

{{- define "aegisai.image" -}}
{{- $svc := index .Values.services .svc -}}
{{ .Values.global.image.registry }}/{{ $svc.image.name }}:{{ $svc.image.tag }}
{{- end -}}

{{- define "aegisai.env" -}}
- name: AEGIS_ENV
  value: {{ .Values.global.env | quote }}
- name: AEGIS_CELL_ID
  value: {{ .Values.global.cellId | quote }}
- name: AEGIS_DB_URL
  valueFrom:
    secretKeyRef:
      name: {{ .Values.postgres.existingSecret }}
      key: url
- name: AEGIS_KAFKA_BOOTSTRAP
  value: {{ .Values.kafka.bootstrap | quote }}
- name: AEGIS_REDIS_URL
  value: {{ .Values.redis.url | quote }}
- name: AEGIS_S3_BUCKET
  value: {{ .Values.s3.bucket | quote }}
- name: AEGIS_S3_REGION
  value: {{ .Values.s3.region | quote }}
- name: AEGIS_TEMPORAL_HOST
  value: {{ .Values.temporal.host | quote }}
- name: AEGIS_TEMPORAL_NAMESPACE
  value: {{ .Values.temporal.namespace | quote }}
{{- end -}}
