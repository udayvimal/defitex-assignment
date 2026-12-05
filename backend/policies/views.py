from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from core.errors import DomainError
from policies import search as policy_search
from policies import services
from policies.models import PolicyChunk, PolicyDocument


class ChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = PolicyChunk
        fields = ["id", "ordinal", "section", "text"]


class DocumentSerializer(serializers.ModelSerializer):
    chunk_count = serializers.IntegerField(source="chunks.count", read_only=True)
    uploaded_by_name = serializers.CharField(source="uploaded_by.display_name", read_only=True, default=None)

    class Meta:
        model = PolicyDocument
        fields = ["id", "title", "filename", "chunk_count", "uploaded_by_name", "created_at"]


class DocumentDetailSerializer(DocumentSerializer):
    chunks = ChunkSerializer(many=True, read_only=True)

    class Meta(DocumentSerializer.Meta):
        fields = [*DocumentSerializer.Meta.fields, "chunks"]


class PolicyViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    queryset = PolicyDocument.objects.select_related("uploaded_by")
    parser_classes = [MultiPartParser, JSONParser]

    def get_serializer_class(self):
        return DocumentDetailSerializer if self.action == "retrieve" else DocumentSerializer

    def create(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise DomainError("Attach the policy in the 'file' field.")
        doc = services.ingest(
            filename=upload.name, content=upload.read(), actor=request.user, title=request.data.get("title", "")
        )
        return Response(DocumentDetailSerializer(doc).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        services.delete(document=instance, actor=self.request.user)

    @action(detail=False, methods=["get"])
    def search(self, request):
        """Same search the assistant uses, exposed so people can check what it would find."""
        hits = policy_search.search(request.query_params.get("q", ""))
        return Response(
            [
                {
                    "chunk_id": h.chunk.id,
                    "document": h.chunk.document.title,
                    "section": h.chunk.section,
                    "text": h.chunk.text,
                    "score": h.score,
                    "matched": h.matched,
                }
                for h in hits
            ]
        )
