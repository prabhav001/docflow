{{- define "docflow.name" -}}
{{- printf "%s" .Release.Name | trunc 50 | trimSuffix "-" -}}
{{- end -}}

{{- define "docflow.labels" -}}
app.kubernetes.io/name: docflow
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "docflow.selector" -}}
app.kubernetes.io/name: docflow
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end -}}

{{- define "docflow.image" -}}
{{- printf "%s/docflow-%s:%s" .root.Values.image.registry .name (required "image.tag is required (a git SHA)" .root.Values.image.tag) -}}
{{- end -}}

{{- define "docflow.podSecurity" -}}
automountServiceAccountToken: false
securityContext:
  runAsNonRoot: true
  runAsUser: {{ . }}
  runAsGroup: {{ . }}
  seccompProfile: { type: RuntimeDefault }
{{- end -}}

{{- define "docflow.containerSecurity" -}}
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities: { drop: [ALL] }
volumeMounts:
  - { name: tmp, mountPath: /tmp }
{{- end -}}

{{- define "docflow.env" -}}
envFrom:
  - configMapRef: { name: {{ include "docflow.name" . }}-config }
  - secretRef: { name: {{ .Values.existingSecret }} }
{{- end -}}
